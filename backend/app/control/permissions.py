"""Least-privilege AgentContext (docs 05 §1): DB tables + tools per agent.
Every access goes through AgentContext; violations raise PermissionError and emit
security.alert (D1 tool allow-list, D2 field ownership)."""
from app.core.events import bus

# table -> set of agents allowed to WRITE
WRITE_MATRIX: dict[str, set[str]] = {
    "messages": {"advisor"},
    "profiles": {"intelligence"},
    "eligibility_results": {"eligibility"},
    "risk_decisions": {"security_fraud"},
    "payments": {"payment_agent"},
    "kpi_snapshots": {"analyst"},
    "forecasts": {"analyst"},
    "recommendations": {"strategy"},
    "gates": {"orchestrator"},
    "incidents": {"containment"},
    "quarantine_registry": {"containment"},
    "audit_ledger": {"audit_writer"},
}

# table -> set of agents allowed to READ (read scopes are wider)
READ_MATRIX: dict[str, set[str]] = {
    "products": {"advisor", "eligibility"},
    "messages": {"advisor", "intelligence"},
    "products": {"advisor", "eligibility"},
    "profiles": {"eligibility", "security_fraud"},
    "borrower_history": {"eligibility", "security_fraud"},
    "sector_medians": {"security_fraud"},
    "applications": {"security_fraud", "payment_agent", "orchestrator"},
    "events": {"security_fraud", "analyst"},
    "quotes": {"payment_agent"},
    "gates": {"payment_agent", "orchestrator"},
    "payments": {"payment_agent", "analyst"},
    "loans": {"analyst"},
    "audit_ledger": {"policy_auditor", "sfda"},
    "kpi_snapshots": {"strategy", "analyst"},
    "incidents": {"containment", "policy_auditor"},
    "quarantine_registry": {"containment", "payment_agent"},
}

# tool allow-list per agent (docs 05 §3: scope tools)
TOOL_ALLOWLIST: dict[str, set[str]] = {
    "advisor": {"list_products", "simulate_quote", "emit_intent", "submit_application"},
    "intelligence": set(),
    "eligibility": set(),
    "security_fraud": set(),
    "payment_agent": {"create_checkout", "expire_checkout"},
    "analyst": {"train_forecast"},
    "strategy": {"reword"},
    "orchestrator": {"resume_gate", "resume_payment", "expire_gate"},
    "containment": {"expire_checkout"},
    "audit_writer": set(),
    "policy_auditor": set(),
    "sfda": set(),
}


class AgentContext:
    """Per-node capability handle. Nodes only touch the DB through it."""

    def __init__(self, agent_name: str, db=None) -> None:
        self.agent_name = agent_name
        self.db = db

    def can_read(self, table: str) -> bool:
        return self.agent_name in READ_MATRIX.get(table, set())

    def can_write(self, table: str) -> bool:
        return self.agent_name in WRITE_MATRIX.get(table, set())

    def read(self, table: str):
        if not self.can_read(table):
            self._violation("D1_read_denied", f"read:{table}")
            raise PermissionError(f"READ_DENIED:{self.agent_name}:{table}")
        return self.db

    def write(self, table: str):
        if not self.can_write(table):
            self._violation("D2_write_denied", f"write:{table}")
            raise PermissionError(f"WRITE_DENIED:{self.agent_name}:{table}")
        return self.db

    def tool(self, name: str):
        if name not in TOOL_ALLOWLIST.get(self.agent_name, set()):
            self._violation("D1_tool_denied", f"tool:{name}")
            raise PermissionError(f"TOOL_DENIED:{self.agent_name}:{name}")
        return True

    def _violation(self, detector: str, detail: str) -> None:
        bus.publish("security.alert", None,
                    {"detector": detector, "severity": "HIGH",
                     "agent": self.agent_name, "detail": detail[:120], "evidence_idx": []})
