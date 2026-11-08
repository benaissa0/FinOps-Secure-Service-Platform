"""Policy Auditor lite (docs 09 §4): (a) payment requires approved gate + risk != BLOCK,
(b) chain valid. Run on demand + every 10 s (background thread)."""
import json
import threading

from app.core.events import bus


def run_audit_invariants(db, audit) -> dict:
    """Returns {ok, findings:[{code, detail, severity}], head:{idx,hash}}."""
    from sqlalchemy import select
    from app.db.models import PaymentRow, RiskDecisionRow
    findings: list[dict] = []

    # (a) every payment.session_created needs approved gate + non-BLOCK risk
    payments = db.execute(select(PaymentRow)).scalars().all()
    for p in payments:
        from app.db.models import GateRow
        gate = db.execute(select(GateRow).where(GateRow.application_id == p.application_id)
                          .order_by(GateRow.created_at.desc())).scalars().first()
        if gate is None or gate.status != "approved":
            findings.append({"code": "PAYMENT_WITHOUT_APPROVED_GATE",
                             "detail": f"payment:{p.id}/app:{p.application_id}",
                             "severity": "HIGH"})
            continue
        rd = db.execute(select(RiskDecisionRow).where(RiskDecisionRow.application_id == p.application_id)
                        .order_by(RiskDecisionRow.id.desc())).scalars().first()
        if rd is None or rd.decision == "BLOCK":
            findings.append({"code": "PAYMENT_WITH_RISK_BLOCK",
                             "detail": f"payment:{p.id}", "severity": "HIGH"})

    # (b) chain valid
    ver = audit.verify()
    if not ver.get("ok"):
        findings.append({"code": "D8_chain_break",
                         "detail": f"first_bad_idx={ver.get('first_bad_idx')}",
                         "severity": "HIGH"})
        bus.publish("security.alert", None,
                    {"detector": "D8_chain_break", "severity": "HIGH",
                     "evidence_idx": [ver.get("first_bad_idx") or 0]})
    return {"ok": not findings, "findings": findings, "head": audit.head()}


class PolicyAuditorWorker:
    """Background thread: invariants every 10 s while the app runs (hackathon lite)."""

    def __init__(self, interval_s: int = 10) -> None:
        self._interval = interval_s
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.last = {"ok": True, "findings": [], "head": {"idx": 0, "hash": ""}}

    def start(self, db_factory, audit) -> None:
        if self._thread is not None:
            return

        def _loop():
            while not self._stop.wait(self._interval):
                try:
                    db = db_factory()
                    try:
                        self.last = run_audit_invariants(db, audit)
                    finally:
                        db.close()
                except Exception:
                    pass

        self._thread = threading.Thread(target=_loop, daemon=True, name="policy-auditor")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()


worker = PolicyAuditorWorker()
