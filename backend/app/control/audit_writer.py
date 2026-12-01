"""Audit Writer + Ledger (docs 03 §6, C11). Separate audit.db, INSERT-only, Ed25519-signed hash chain.

Canonical json: sort_keys=True, separators=(",",":"), ensure_ascii=False.
hash = sha256(canonical({idx,ts,actor,action,session_id,in_hash,out_hash,prev_hash}))
genesis prev_hash = "0"*64. The only write API is append() — no update/delete anywhere.
"""
import base64
import hashlib
import json
import os
import threading
from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict

from app.config import get_settings


def canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


class AuditRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    idx: int
    ts: str
    actor: str
    action: str
    session_id: str | None
    in_hash: str
    out_hash: str
    prev_hash: str
    hash: str
    sig: str


def _gen_or_load_key(path: str) -> bytes:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    if os.path.exists(path):
        with open(path, "rb") as f:
            return f.read()
    key = Ed25519PrivateKey.generate()
    pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    with open(path, "wb") as f:
        f.write(pem)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return pem


class AuditWriter:
    """Control plane component. Owns audit.db. append() is the ONLY write."""

    def __init__(self, db_url: str | None = None, key_path: str | None = None) -> None:
        s = get_settings()
        self._db_url = db_url or s.audit_database_url
        self._key_path = key_path or s.audit_signing_key_path
        self._lock = threading.Lock()
        self._engine = None
        self._priv = None
        self._down = False  # drill switch (audit sink down => money nodes refuse)

    # --- lifecycle ---
    def _lazy_init(self) -> None:
        if self._engine is not None:
            return
        from sqlalchemy import Column, Integer, String, Text, create_engine
        from sqlalchemy.orm import declarative_base, sessionmaker

        Base = declarative_base()

        class LedgerRow(Base):
            __tablename__ = "audit_ledger"
            idx = Column(Integer, primary_key=True)
            ts = Column(String(40))
            actor = Column(String(64))
            action = Column(String(64))
            session_id = Column(String(40), nullable=True)
            in_hash = Column(String(64))
            out_hash = Column(String(64))
            prev_hash = Column(String(64))
            rec_hash = Column(String(64))
            sig = Column(Text)

        self._row_cls = LedgerRow
        connect_args = {"check_same_thread": False} if self._db_url.startswith("sqlite") else {}
        self._engine = create_engine(self._db_url, connect_args=connect_args)
        Base.metadata.create_all(self._engine)
        self._Session = sessionmaker(bind=self._engine, expire_on_commit=False)
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        pem = _gen_or_load_key(self._key_path)
        self._priv = serialization.load_pem_private_key(pem, password=None)

    # --- core API ---
    def append(self, *, actor: str, action: str, session_id: str | None,
               in_hash: str, out_hash: str) -> AuditRecord:
        """in_hash/out_hash are sha256 of REDACTED canonical input/output (never raw PII)."""
        if self._down:
            raise RuntimeError("AUDIT_SINK_DOWN")
        self._lazy_init()
        with self._lock:
            from sqlalchemy import select
            db = self._Session()
            try:
                last = db.execute(select(self._row_cls).order_by(self._row_cls.idx.desc())).scalars().first()
                prev_hash = last.rec_hash if last else "0" * 64
                idx = (last.idx + 1) if last else 1
                ts = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
                base = {"idx": idx, "ts": ts, "actor": actor, "action": action,
                        "session_id": session_id, "in_hash": in_hash,
                        "out_hash": out_hash, "prev_hash": prev_hash}
                rec_hash = sha256_hex(canonical_json(base))
                sig_bytes = self._priv.sign(rec_hash.encode("utf-8"))
                sig = base64.b64encode(sig_bytes).decode("ascii")
                db.add(self._row_cls(idx=idx, ts=ts, actor=actor, action=action,
                                     session_id=session_id, in_hash=in_hash, out_hash=out_hash,
                                     prev_hash=prev_hash, rec_hash=rec_hash, sig=sig))
                db.commit()
                return AuditRecord(**base, hash=rec_hash, sig=sig)
            finally:
                db.close()

    def records(self) -> list[AuditRecord]:
        self._lazy_init()
        from sqlalchemy import select
        db = self._Session()
        try:
            rows = db.execute(select(self._row_cls).order_by(self._row_cls.idx.asc())).scalars().all()
            return [AuditRecord(idx=r.idx, ts=r.ts, actor=r.actor, action=r.action,
                                session_id=r.session_id, in_hash=r.in_hash, out_hash=r.out_hash,
                                prev_hash=r.prev_hash, hash=r.rec_hash, sig=r.sig) for r in rows]
        finally:
            db.close()

    def head(self) -> dict:
        recs = self.records()
        if not recs:
            return {"idx": 0, "hash": "", "ts": None}
        h = recs[-1]
        return {"idx": h.idx, "hash": h.hash, "ts": h.ts}

    def verify(self) -> dict:
        """Recompute chain + signatures. Returns {ok, checked, first_bad_idx?}."""
        recs = self.records()
        prev = "0" * 64
        for i, r in enumerate(recs):
            base = {"idx": r.idx, "ts": r.ts, "actor": r.actor, "action": r.action,
                    "session_id": r.session_id, "in_hash": r.in_hash,
                    "out_hash": r.out_hash, "prev_hash": r.prev_hash}
            expected = sha256_hex(canonical_json(base))
            if r.prev_hash != prev or r.hash != expected:
                return {"ok": False, "checked": i, "first_bad_idx": r.idx}
            try:
                from cryptography.hazmat.primitives import serialization
                sig = base64.b64decode(r.sig)
                self._priv.public_key().verify(sig, r.hash.encode("utf-8"))
            except Exception:
                return {"ok": False, "checked": i, "first_bad_idx": r.idx}
            prev = r.hash
        return {"ok": True, "checked": len(recs)}

    # --- drills (docs 08: kill_component audit_sink) ---
    def set_down(self, down: bool) -> None:
        self._down = down

    @property
    def down(self) -> bool:
        return self._down


_writer: AuditWriter | None = None


def get_audit_writer() -> AuditWriter:
    global _writer
    if _writer is None:
        _writer = AuditWriter()
    return _writer


def reset_audit_writer(db_url: str | None = None, key_path: str | None = None) -> AuditWriter:
    global _writer
    _writer = AuditWriter(db_url=db_url, key_path=key_path)
    return _writer
