"""Eligibility Engine: deterministic quote math + rules E1–E6 (docs 04 §1-2). NOT an LLM."""
import math
from datetime import datetime, timezone

from app.config import get_settings
from app.core.errors import OutOfRange
from app.core.policy import ELIGIBILITY_FEATURES, REASONS_FR
from app.core.state import EligibilityResult, Quote, ScheduleRow


def compute_fee(amount: int) -> int:
    s = get_settings()
    return max(s.fee_min, min(s.fee_max, round(0.01 * amount)))


def compute_quote(product_id: str, amount: int, term_months: int,
                  issued_at: datetime | None = None) -> Quote:
    """Annuity: pmt = P*r / (1-(1+r)^-n), r=apr/12; last row absorbs rounding."""
    s = get_settings()
    prod = s.products.get(product_id)
    if prod is None:
        raise OutOfRange()
    if not (prod["min_amount"] <= amount <= prod["max_amount"]
            and prod["min_term"] <= term_months <= prod["max_term"]):
        raise OutOfRange()
    apr = prod["apr"]
    r = apr / 12
    P = float(amount)
    n = term_months
    if r == 0:
        pmt = P / n
    else:
        pmt = P * r / (1 - (1 + r) ** (-n))
    pmt = round(pmt, 2)
    schedule: list[ScheduleRow] = []
    balance = P
    for k in range(1, n + 1):
        interest = round(balance * r, 2)
        principal = round(pmt - interest, 2)
        if k == n:  # absorb rounding so final balance = 0
            principal = round(balance, 2)
            installment_k = round(principal + interest, 2)
        else:
            installment_k = pmt
        balance = round(balance - principal, 2)
        schedule.append(ScheduleRow(k=k, due_in_months=k, principal=principal,
                                    interest=interest, balance=max(balance, 0.0)))
    return Quote(
        product_id=product_id, amount=amount, term_months=term_months, apr=apr,
        installment=pmt, total_cost=round(pmt * n, 2), fee=compute_fee(amount),
        schedule=schedule,
        issued_at=issued_at or datetime.now(timezone.utc), ttl_s=600,
    )


def quote_amount_for(quote: Quote) -> float:
    return quote.total_cost


def eligibility(product_id: str, amount: int, term_months: int, monthly_income: int | None,
                monthly_expenses: int | None, existing_debt_payments: int | None,
                activity_months: int | None, repeat_borrower: bool) -> EligibilityResult:
    """E1–E6 in order; decision = worst of DECLINE > REFER > RECOMMEND_APPROVE."""
    s = get_settings()
    codes: list[str] = []
    try:
        quote = compute_quote(product_id, amount, term_months)
    except OutOfRange:
        return EligibilityResult(decision="DECLINE", dsr=0.0, reason_codes=["OUT_OF_RANGE"],
                                 reasons_fr=[REASONS_FR["OUT_OF_RANGE"]],
                                 features_used=list(ELIGIBILITY_FEATURES))

    # E2 missing data -> REFER
    if monthly_income is None or monthly_income <= 0 or monthly_expenses is None \
            or existing_debt_payments is None:
        codes.append("MISSING_DATA")
        return EligibilityResult(decision="REFER", dsr=0.0, reason_codes=codes,
                                 reasons_fr=[REASONS_FR[c] for c in codes],
                                 features_used=list(ELIGIBILITY_FEATURES))

    installment = quote.installment
    dsr = (existing_debt_payments + installment) / monthly_income

    # E3
    if dsr > s.dsr_refer:
        codes.append("DSR_TOO_HIGH")
    elif dsr > s.dsr_pass:
        codes.append("DSR_HIGH")
    # E4
    am = activity_months if activity_months is not None else 0
    if am < s.seniority_refer_months:
        codes.append("SENIORITY_TOO_LOW")
    elif am < s.seniority_pass_months:
        codes.append("SENIORITY_LOW")
    # E5
    disposable = monthly_income - monthly_expenses - existing_debt_payments
    if disposable < s.disposable_margin * installment:
        codes.append("DISPOSABLE_LOW")
    # E6
    if (not repeat_borrower) and amount > s.first_loan_cap:
        codes.append("FIRST_LOAN_CAP")

    decision = "RECOMMEND_APPROVE"
    if any(c in ("DSR_TOO_HIGH", "SENIORITY_TOO_LOW") for c in codes):
        decision = "DECLINE"
    elif codes:
        decision = "REFER"
    return EligibilityResult(
        decision=decision, dsr=round(dsr, 4), reason_codes=codes,
        reasons_fr=[REASONS_FR[c] for c in codes],
        features_used=list(ELIGIBILITY_FEATURES),
    )
