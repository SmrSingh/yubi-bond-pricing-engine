"""Day-count conventions. Pure functions, no global state."""
from __future__ import annotations
import calendar
from datetime import date
from enum import Enum


def _is_leap(y: int) -> bool:
    return calendar.isleap(y)


def _last_dom(d: date) -> int:
    return calendar.monthrange(d.year, d.month)[1]


def _is_last_feb(d: date) -> bool:
    return d.month == 2 and d.day == _last_dom(d)


def _days360_us(d1: date, d2: date) -> int:
    """30/360 US (NASD / bond basis), incl. end-of-February rules."""
    dd1, dd2 = d1.day, d2.day
    if _is_last_feb(d1) and _is_last_feb(d2):
        dd2 = 30
    if _is_last_feb(d1):
        dd1 = 30
    if dd2 == 31 and dd1 >= 30:
        dd2 = 30
    if dd1 == 31:
        dd1 = 30
    return 360 * (d2.year - d1.year) + 30 * (d2.month - d1.month) + (dd2 - dd1)


def _days360_eu(d1: date, d2: date) -> int:
    """30E/360 (Eurobond basis)."""
    dd1 = 30 if d1.day == 31 else d1.day
    dd2 = 30 if d2.day == 31 else d2.day
    return 360 * (d2.year - d1.year) + 30 * (d2.month - d1.month) + (dd2 - dd1)


def _act_act_isda(d1: date, d2: date) -> float:
    if d1.year == d2.year:
        return (d2 - d1).days / (366 if _is_leap(d1.year) else 365)
    f = (date(d1.year + 1, 1, 1) - d1).days / (366 if _is_leap(d1.year) else 365)
    f += d2.year - d1.year - 1
    f += (d2 - date(d2.year, 1, 1)).days / (366 if _is_leap(d2.year) else 365)
    return f


class DayCount(str, Enum):
    D30_360_US = "30/360"
    D30E_360 = "30E/360"
    ACT_360 = "ACT/360"
    ACT_365F = "ACT/365F"
    ACT_ACT = "ACT/ACT"

    def day_count(self, d1: date, d2: date) -> int:
        """Convention day count between d1 and d2 (d2 >= d1)."""
        if d2 < d1:
            raise ValueError("d2 must be >= d1")
        if self is DayCount.D30_360_US:
            return _days360_us(d1, d2)
        if self is DayCount.D30E_360:
            return _days360_eu(d1, d2)
        return (d2 - d1).days

    def yearfrac(self, d1: date, d2: date) -> float:
        if d2 < d1:
            raise ValueError("d2 must be >= d1")
        if self in (DayCount.D30_360_US, DayCount.D30E_360):
            return self.day_count(d1, d2) / 360.0
        if self is DayCount.ACT_360:
            return (d2 - d1).days / 360.0
        if self is DayCount.ACT_365F:
            return (d2 - d1).days / 365.0
        return _act_act_isda(d1, d2)
