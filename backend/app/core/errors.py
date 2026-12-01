"""Typed errors (fail-closed everywhere)."""


class PolicyViolation(RuntimeError):
    """A control invariant (C2, C11, C13...) was violated. Always fatal to the flow."""


class ConsentRequired(RuntimeError):
    pass


class OutOfRange(ValueError):
    def __init__(self) -> None:
        super().__init__("OUT_OF_RANGE")


class AuthError(RuntimeError):
    pass


class GateExpired(RuntimeError):
    pass


class Quarantined(RuntimeError):
    pass


class AuditDown(RuntimeError):
    """Audit sink unavailable: money-moving nodes must refuse (C11)."""


class RiskDown(RuntimeError):
    """Risk engine unavailable -> BLOCK (C6)."""
