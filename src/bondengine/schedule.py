"""Coupon schedule generation (backward from maturity, end-of-month aware)."""
from __future__ import annotations
import calendar
from datetime import date


def is_month_end(d: date) -> bool:
    return d.day == calendar.monthrange(d.year, d.month)[1]


def add_months(d: date, n: int, eom: bool) -> date:
    """Shift by n months. Computed from the anchor date (never iteratively) so
    clamping at short months cannot cause day-of-month drift."""
    y, m0 = divmod(d.year * 12 + d.month - 1 + n, 12)
    m = m0 + 1
    last = calendar.monthrange(y, m)[1]
    return date(y, m, last if eom else min(d.day, last))


def surrounding_dates(maturity: date, settle: date, frequency: int):
    """Return (prev, next, coupon_dates) where prev <= settle < next and
    coupon_dates are all payment dates from `next` through `maturity`."""
    if settle >= maturity:
        raise ValueError("settlement must be before maturity")
    step = 12 // frequency
    eom = is_month_end(maturity)
    desc = [maturity]
    i = 1
    while True:
        d = add_months(maturity, -step * i, eom)
        desc.append(d)
        if d <= settle:
            break
        i += 1
    prev, nxt = desc[-1], desc[-2]
    return prev, nxt, tuple(reversed(desc[:-1]))
