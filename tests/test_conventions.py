from concurrent.futures import ThreadPoolExecutor
from datetime import date
import pytest
from bondengine import (Bond, DayCount, build_plan, clean_price, price_bond,
                        yield_from_clean_price)

# Published examples from Microsoft's Excel PRICE and YIELD documentation
# (semiannual, basis 0 = US 30/360).
SETTLE = date(2008, 2, 15)


def test_excel_price_example():
    plan = build_plan(Bond(date(2017, 11, 15), 0.0575, 2), SETTLE)
    assert clean_price(plan, 0.065) == pytest.approx(94.63, abs=0.005)


def test_excel_yield_example():
    plan = build_plan(Bond(date(2016, 11, 15), 0.0575, 2), SETTLE)
    assert yield_from_clean_price(plan, 95.04287) == pytest.approx(0.065, abs=1e-6)


@pytest.mark.parametrize("dc,basis", [(DayCount.ACT_360, 360),
                                      (DayCount.ACT_365F, 365)])
def test_actual_basis_coupons_and_accrued(dc, basis):
    # periods: 2026-06-15 -> 2026-12-15 (183 days) -> 2027-06-15 (182 days)
    plan = build_plan(Bond(date(2027, 6, 15), 0.08, 2, dc), date(2026, 9, 15))
    assert plan.flows[0] == pytest.approx(8 * 183 / basis)
    assert plan.flows[1] == pytest.approx(100 + 8 * 182 / basis)
    assert plan.accrued == pytest.approx(8 * 92 / basis)


def test_threaded_batch_matches_serial():
    jobs = [(Bond(date(2030 + i % 20, 6, 15), 0.07, 2, dc), date(2026, 12, 4), 0.071)
            for i in range(40) for dc in DayCount]
    serial = [price_bond(*j) for j in jobs]
    with ThreadPoolExecutor(max_workers=8) as pool:
        assert list(pool.map(lambda j: price_bond(*j), jobs)) == serial
