from datetime import date, timedelta
from decimal import Decimal, getcontext
import pytest
from hypothesis import given, settings, strategies as st
from bondengine import (Bond, DayCount, build_plan, dirty_price, clean_price,
                        yield_from_clean_price, risk_measures, price_bond,
                        MaturedBondError, SolverError, quote)

SETTLE = date(2026, 12, 4)


@st.composite
def bonds_and_settle(draw):
    settle = draw(st.dates(date(2005, 1, 1), date(2040, 12, 31)))
    mat = settle + timedelta(days=draw(st.integers(30, 365 * 40)))
    b = Bond(maturity=mat,
             coupon_rate=draw(st.sampled_from([0.0, 0.005, 0.04, 0.0725, 0.12])),
             frequency=draw(st.sampled_from([1, 2, 4, 12])),
             day_count=draw(st.sampled_from(list(DayCount))))
    return b, settle


yields = st.floats(-0.02, 0.20, allow_nan=False)


@settings(max_examples=300, deadline=None)
@given(bonds_and_settle(), yields)
def test_roundtrip_price_yield_price(bs, y):
    b, s = bs
    plan = build_plan(b, s)
    clean = clean_price(plan, y)
    y2 = yield_from_clean_price(plan, clean)
    assert clean_price(plan, y2) == pytest.approx(clean, abs=1e-8)


@settings(max_examples=300, deadline=None)
@given(bonds_and_settle(), st.floats(-0.02, 0.15), st.floats(1e-4, 0.03))
def test_price_strictly_decreasing_in_yield(bs, y, dy):
    b, s = bs
    plan = build_plan(b, s)
    assert dirty_price(plan, y + dy) < dirty_price(plan, y)


@settings(max_examples=200, deadline=None)
@given(bonds_and_settle(), yields)
def test_convexity_and_duration_positive(bs, y):
    b, s = bs
    r = risk_measures(build_plan(b, s), y)
    assert r["convexity"] > 0 and r["modified_duration"] > 0
    # modified = Macaulay / (1 + y/f): >= for y >= 0, <= for y < 0
    if y >= 0:
        assert r["macaulay_duration"] >= r["modified_duration"]
    else:
        assert r["macaulay_duration"] <= r["modified_duration"]


@pytest.mark.parametrize("freq", [1, 2, 4, 12])
@pytest.mark.parametrize("dc", [DayCount.D30_360_US, DayCount.D30E_360,
                                DayCount.ACT_ACT])
def test_par_bond_on_coupon_date(freq, dc):
    """yield == coupon on a coupon date  =>  clean == 100, accrued == 0."""
    b = Bond(date(2030, 6, 15), 0.0725, freq, dc)
    settle = date(2026, 6, 15)  # coupon date for all frequencies (June 15 grid)
    plan = build_plan(b, settle)
    assert plan.accrued == 0.0
    assert clean_price(plan, 0.0725) == pytest.approx(100.0, abs=1e-9)


def test_zero_coupon_closed_form():
    b = Bond(date(2029, 12, 31), 0.0, 2, DayCount.ACT_ACT)
    plan = build_plan(b, SETTLE)
    y = 0.069
    expected = 100.0 / (1 + y / 2) ** plan.times[-1]
    assert dirty_price(plan, y) == pytest.approx(expected, rel=1e-13)
    assert plan.accrued == 0.0


def test_cashflow_sum_matches_term_sheet():
    b = Bond(date(2031, 3, 31), 0.095, 4, DayCount.ACT_365F)
    plan = build_plan(b, SETTLE)
    days = (b.maturity - plan.prev).days
    assert sum(plan.flows) == pytest.approx(100 * 0.095 * days / 365 + 100.0, abs=1e-9)
    assert plan.dates[-1] == b.maturity


def test_decimal_reference_parity():
    """Independent 50-digit Decimal recomputation agrees with float engine."""
    getcontext().prec = 50
    for b in [Bond(date(2036, 6, 15), 0.0725, 2, DayCount.D30_360_US),
              Bond(date(2056, 1, 15), 0.045, 2, DayCount.ACT_ACT),
              Bond(date(2028, 11, 30), 0.11, 12, DayCount.ACT_360)]:
        plan = build_plan(b, SETTLE)
        y = Decimal("0.0615")
        base = Decimal(1) + y / plan.freq
        ref = sum(Decimal(cf) / base ** Decimal(t)
                  for cf, t in zip(plan.flows, plan.times))
        assert float(ref) == pytest.approx(dirty_price(plan, 0.0615), rel=1e-12)


def test_dv01_matches_finite_difference():
    plan = build_plan(Bond(date(2036, 6, 15), 0.0725, 2, DayCount.D30_360_US), SETTLE)
    y, h = 0.07, 1e-5
    fd = -(dirty_price(plan, y + h) - dirty_price(plan, y - h)) / (2 * h) * 1e-4
    assert risk_measures(plan, y)["dv01"] == pytest.approx(fd, rel=1e-6)


def test_deterministic_across_runs():
    b = Bond(date(2036, 6, 15), 0.0725, 2, DayCount.ACT_ACT)
    outs = {repr(price_bond(b, SETTLE, 0.0712)) for _ in range(50)}
    assert len(outs) == 1


def test_negative_yield_ok_and_floor_enforced():
    b = Bond(date(2030, 9, 15), 0.005, 1, DayCount.ACT_ACT)
    plan = build_plan(b, SETTLE)
    assert clean_price(plan, -0.004) > 100.0
    with pytest.raises(SolverError):
        dirty_price(plan, -1.5)


def test_infeasible_prices_rejected():
    plan = build_plan(Bond(date(2030, 9, 15), 0.05, 2), SETTLE)
    with pytest.raises(SolverError):
        yield_from_clean_price(plan, -5.0)
    with pytest.raises(SolverError):
        yield_from_clean_price(plan, 1e9)


@pytest.mark.parametrize("settle", [date(2030, 9, 15), date(2031, 1, 1)])
def test_matured_bond_rejected(settle):
    with pytest.raises(MaturedBondError):
        build_plan(Bond(date(2030, 9, 15), 0.05, 2), settle)


@pytest.mark.parametrize("kwargs", [
    dict(coupon_rate=-0.01), dict(coupon_rate=1.5), dict(frequency=3),
    dict(face=0), dict(redemption=-1)])
def test_malformed_term_sheet_rejected(kwargs):
    base = dict(maturity=date(2030, 1, 1), coupon_rate=0.05)
    base.update(kwargs)
    with pytest.raises(ValueError):
        Bond(**base)


def test_very_long_tenor_and_leap_maturity():
    plan = build_plan(Bond(date(2096, 2, 29), 0.04, 2, DayCount.ACT_ACT), SETTLE)
    assert len(plan.flows) > 130
    y = yield_from_clean_price(plan, 70.0)
    assert clean_price(plan, y) == pytest.approx(70.0, abs=1e-8)


def test_quote_bankers_rounding():
    assert quote(0.1234565, 6) == Decimal("0.123456")
    assert quote(0.1234575, 6) == Decimal("0.123458")
