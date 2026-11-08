import math

import pytest

from app.agents.eligibility import compute_fee, compute_quote, eligibility
from app.core.errors import OutOfRange
from app.core.policy import ELIGIBILITY_FEATURES, FORBIDDEN_FEATURES


def test_quote_vector():
    q = compute_quote("MA", 2000, 12)
    assert abs(q.installment - 181.46) <= 0.01
    assert q.fee == 20  # max(20, min(150, round(0.01*2000)))
    assert len(q.schedule) == 12
    assert math.isclose(q.schedule[-1].balance, 0.0, abs_tol=0.01)
    assert math.isclose(sum(r.principal for r in q.schedule), 2000.0, abs_tol=0.06)


def test_fee_bounds():
    assert compute_fee(500) == 20
    assert compute_fee(20000) == 150
    assert compute_fee(8000) == 80


def test_out_of_range():
    with pytest.raises(OutOfRange):
        compute_quote("MA", 100, 6)  # below min
    with pytest.raises(OutOfRange):
        compute_quote("MA", 6000, 12)  # above max
    with pytest.raises(OutOfRange):
        compute_quote("TE", 1000, 24)  # term above max
    with pytest.raises(OutOfRange):
        compute_quote("XX", 1000, 12)


def test_eligibility_happy():
    # Amina: 1800/12, income 1400, exp 650, debts 0, 18m seniority, repeat
    r = eligibility("MA", 1800, 12, 1400, 650, 0, 18, True)
    q = compute_quote("MA", 1800, 12)
    assert math.isclose(r.dsr, q.installment / 1400, abs_tol=1e-4)
    assert r.decision == "RECOMMEND_APPROVE"
    assert r.reason_codes == []


def test_eligibility_dsr_too_high_decline():
    # Slim: income 500, debts 150, 2000/12 → DSR > 0.5
    r = eligibility("MA", 2000, 12, 500, 100, 150, 18, True)
    assert r.decision == "DECLINE"
    assert "DSR_TOO_HIGH" in r.reason_codes


def test_eligibility_refer_paths():
    # DSR between 0.40 and 0.50 -> REFER DSR_HIGH (installment 181.46 / 400 ≈ 0.454)
    r = eligibility("MA", 2000, 12, 400, 100, 0, 18, True)
    assert r.decision == "REFER" and "DSR_HIGH" in r.reason_codes
    # seniority 4 months -> REFER
    r2 = eligibility("MA", 800, 6, 900, 300, 0, 4, True)
    assert "SENIORITY_LOW" in r2.reason_codes and r2.decision in ("REFER", "DECLINE")
    # first loan > 3000 -> REFER
    r3 = eligibility("EA", 5000, 24, 3000, 800, 0, 24, False)
    assert "FIRST_LOAN_CAP" in r3.reason_codes


def test_eligibility_missing_data():
    r = eligibility("MA", 1000, 6, None, None, None, 12, True)
    assert r.decision == "REFER" and "MISSING_DATA" in r.reason_codes


def test_eligibility_features_clean():
    feats = set(ELIGIBILITY_FEATURES)
    for banned in FORBIDDEN_FEATURES:
        assert banned not in feats
    r = eligibility("MA", 1000, 6, 900, 300, 0, 12, True)
    assert set(r.features_used) == feats


def test_eligibility_out_of_range_decline():
    r = eligibility("MA", 99999, 6, 900, 300, 0, 12, True)
    assert r.decision == "DECLINE" and "OUT_OF_RANGE" in r.reason_codes
