from datetime import date
import pytest
from bondengine.daycount import DayCount
from bondengine.schedule import add_months, surrounding_dates, is_month_end


def test_30_360_us_known_values():
    assert DayCount.D30_360_US.day_count(date(2024, 1, 31), date(2024, 3, 31)) == 60
    # both last day of Feb -> 30 rule
    assert DayCount.D30_360_US.day_count(date(2023, 2, 28), date(2024, 2, 29)) == 360
    assert DayCount.D30_360_US.day_count(date(2024, 1, 30), date(2024, 1, 31)) == 0


def test_30e_360_known_values():
    assert DayCount.D30E_360.day_count(date(2024, 1, 31), date(2024, 3, 31)) == 60
    assert DayCount.D30E_360.day_count(date(2024, 1, 15), date(2024, 1, 31)) == 15


def test_act_act_isda_isda_reference_example():
    # ISDA reference: 2003-11-01 -> 2004-05-01 = 61/365 + 121/366
    got = DayCount.ACT_ACT.yearfrac(date(2003, 11, 1), date(2004, 5, 1))
    assert got == pytest.approx(61 / 365 + 121 / 366, abs=1e-12)


def test_act_basis_and_leap_year():
    assert DayCount.ACT_360.yearfrac(date(2024, 1, 1), date(2025, 1, 1)) == 366 / 360
    assert DayCount.ACT_365F.yearfrac(date(2024, 1, 1), date(2025, 1, 1)) == 366 / 365


def test_reversed_dates_rejected():
    with pytest.raises(ValueError):
        DayCount.ACT_360.day_count(date(2025, 1, 2), date(2025, 1, 1))


def test_month_end_roll_from_feb29_maturity():
    prev, nxt, dates = surrounding_dates(date(2028, 2, 29), date(2026, 12, 4), 2)
    assert prev == date(2026, 8, 31) and nxt == date(2027, 2, 28)
    assert all(is_month_end(d) for d in dates)
    assert dates[-1] == date(2028, 2, 29)


def test_no_day_drift_for_day_31_non_eom_anchor():
    # anchor Jan 30 (not EOM); Feb clamps to 28/29 but Aug returns to 30
    d = date(2025, 1, 30)
    assert add_months(d, 1, False) == date(2025, 2, 28)
    assert add_months(d, 7, False) == date(2025, 8, 30)


def test_settle_on_coupon_date_makes_that_date_prev():
    prev, nxt, _ = surrounding_dates(date(2030, 6, 15), date(2025, 6, 15), 2)
    assert prev == date(2025, 6, 15) and nxt == date(2025, 12, 15)


def test_settle_on_or_after_maturity_rejected():
    with pytest.raises(ValueError):
        surrounding_dates(date(2030, 6, 15), date(2030, 6, 15), 2)
