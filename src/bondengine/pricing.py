"""Pricing, accrued interest, yield solver and risk measures.

Convention (documented, tested):
  * Street/ICMA-style yield with the bond's compounding frequency f.
  * w = 1 - elapsed, elapsed = DC(prev, settle) / DC(prev, next); the k-th
    remaining cash flow is discounted at (1 + y/f) ** (w + k).
  * Accrued = coupon_per_period * elapsed; clean = dirty - accrued.
  * Settlement ON a coupon date: that coupon belongs to the seller (ex-coupon),
    so elapsed = 0 and accrued = 0.
  * Stub periods are treated as regular periods anchored backward from maturity.
"""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_EVEN
from .bond import Bond
from .schedule import surrounding_dates


class MaturedBondError(ValueError):
    """Settlement is on/after maturity."""


class SolverError(ValueError):
    """Yield cannot be bracketed / target price infeasible."""


@dataclass(frozen=True)
class CashflowPlan:
    freq: int
    times: tuple      # in coupon periods from settlement
    flows: tuple      # per-bond-face cash flows
    accrued: float
    prev: date
    next: date
    dates: tuple


def build_plan(bond: Bond, settle: date) -> CashflowPlan:
    if settle >= bond.maturity:
        raise MaturedBondError("settlement on/after maturity")
    prev, nxt, dates = surrounding_dates(bond.maturity, settle, bond.frequency)
    dc = bond.day_count
    elapsed = dc.day_count(prev, settle) / dc.day_count(prev, nxt)
    w = 1.0 - elapsed
    c = bond.face * bond.coupon_rate / bond.frequency
    n = len(dates)
    times = tuple(w + k for k in range(n))
    flows = [c] * n
    flows[-1] += bond.redemption * bond.face / 100.0
    return CashflowPlan(bond.frequency, times, tuple(flows), c * elapsed,
                        prev, nxt, dates)


def dirty_price(plan: CashflowPlan, y: float) -> float:
    base = 1.0 + y / plan.freq
    if base <= 0.0:
        raise SolverError("yield <= -frequency (discount factor undefined)")
    v = 1.0 / base
    return sum(cf * v ** t for cf, t in zip(plan.flows, plan.times))


def accrued_interest(plan: CashflowPlan) -> float:
    return plan.accrued


def clean_price(plan: CashflowPlan, y: float) -> float:
    return dirty_price(plan, y) - plan.accrued


def _price_and_slope(plan: CashflowPlan, y: float):
    f = plan.freq
    base = 1.0 + y / f
    v = 1.0 / base
    p = d = 0.0
    for cf, t in zip(plan.flows, plan.times):
        pv = cf * v ** t
        p += pv
        d -= pv * t / (f * base)
    return p, d


def yield_from_clean_price(plan: CashflowPlan, clean: float,
                           tol: float = 1e-12) -> float:
    """Safeguarded Newton: Newton steps kept inside a shrinking bisection
    bracket, so convergence is guaranteed (price is strictly decreasing in y)."""
    target = clean + plan.accrued
    if not (target > 0.0):
        raise SolverError("non-positive target dirty price")
    lo = -0.99
    if dirty_price(plan, lo) < target:
        raise SolverError("price too high: implied yield below -99%")
    hi = 1.0
    while dirty_price(plan, hi) > target:
        hi *= 2.0
        if hi > 1e4:
            raise SolverError("price too low: yield not bracketable")
    y = 0.5 * (lo + hi)
    for _ in range(200):
        p, d = _price_and_slope(plan, y)
        err = p - target
        if abs(err) < tol:
            return y
        if err > 0:
            lo = y
        else:
            hi = y
        step = y - err / d if d != 0.0 else None
        y = step if (step is not None and lo < step < hi) else 0.5 * (lo + hi)
        if hi - lo < 1e-15:
            break
    return y


def risk_measures(plan: CashflowPlan, y: float) -> dict:
    """Macaulay/modified duration (years), convexity (years^2), DV01 (per bp)."""
    f = plan.freq
    base = 1.0 + y / f
    v = 1.0 / base
    p = mac = cvx = 0.0
    for cf, t in zip(plan.flows, plan.times):
        pv = cf * v ** t
        p += pv
        mac += pv * t / f
        cvx += pv * t * (t + 1.0) / (f * f * base * base)
    mac /= p
    cvx /= p
    mod = mac / base
    return {"macaulay_duration": mac, "modified_duration": mod,
            "convexity": cvx, "dv01": mod * p * 1e-4}


def quote(x: float, places: int = 6) -> Decimal:
    """Deterministic quoting: banker's rounding on the shortest repr."""
    return Decimal(repr(x)).quantize(Decimal(1).scaleb(-places),
                                     rounding=ROUND_HALF_EVEN)


def price_bond(bond: Bond, settle: date, y: float) -> dict:
    plan = build_plan(bond, settle)
    d = dirty_price(plan, y)
    out = {"dirty": d, "clean": d - plan.accrued, "accrued": plan.accrued,
           "yield": y, "next_coupon": plan.next.isoformat(),
           "n_cashflows": len(plan.flows)}
    out.update(risk_measures(plan, y))
    return out
