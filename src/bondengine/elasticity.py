"""Price elasticity of demand: constant-elasticity (log-log OLS) model.

    ln Q = a + e * ln P   =>   e = d ln Q / d ln P   (e < 0 for normal demand)
"""
from __future__ import annotations
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class ElasticityFit:
    elasticity: float
    intercept: float
    r2: float
    stderr: float       # nan if n == 2
    n: int

    def demand_at(self, price: float) -> float:
        if price <= 0:
            raise ValueError("price must be positive")
        return math.exp(self.intercept) * price ** self.elasticity

    def revenue_change_pct(self, price_change_pct: float) -> float:
        """Exact % revenue change for a % price change under the fitted model."""
        r = 1.0 + price_change_pct / 100.0
        if r <= 0:
            raise ValueError("price change would make price non-positive")
        return (r ** (1.0 + self.elasticity) - 1.0) * 100.0


def fit_constant_elasticity(prices, quantities) -> ElasticityFit:
    if len(prices) != len(quantities):
        raise ValueError("length mismatch")
    n = len(prices)
    if n < 2:
        raise ValueError("need at least 2 observations")
    if any(p <= 0 for p in prices) or any(q <= 0 for q in quantities):
        raise ValueError("prices and quantities must be positive")
    x = [math.log(p) for p in prices]
    y = [math.log(q) for q in quantities]
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    if sxx < 1e-18:
        raise ValueError("prices have no variation; elasticity unidentified")
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    e = sxy / sxx
    a0 = my - e * mx
    sse = sum((b - (a0 + e * a)) ** 2 for a, b in zip(x, y))
    syy = sum((b - my) ** 2 for b in y)
    r2 = 1.0 - sse / syy if syy > 0 else 1.0
    se = math.sqrt(sse / (n - 2) / sxx) if n > 2 else float("nan")
    return ElasticityFit(e, a0, r2, se, n)
