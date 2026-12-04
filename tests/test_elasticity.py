import math
import pytest
from bondengine import fit_constant_elasticity


def test_recovers_known_elasticity_exactly():
    prices = [95, 98, 100, 103, 108]
    q = [5000 * p ** -1.7 for p in prices]
    fit = fit_constant_elasticity(prices, q)
    assert fit.elasticity == pytest.approx(-1.7, abs=1e-10)
    assert fit.r2 == pytest.approx(1.0)


def test_revenue_change_sign_flips_at_unit_elasticity():
    q = [1000 / p for p in (98, 100, 102)]          # e = -1
    assert fit_constant_elasticity([98, 100, 102], q).revenue_change_pct(5) == pytest.approx(0, abs=1e-9)
    q2 = [1000 * p ** -0.5 for p in (98, 100, 102)]  # inelastic
    assert fit_constant_elasticity([98, 100, 102], q2).revenue_change_pct(5) > 0


def test_demand_at_matches_data():
    fit = fit_constant_elasticity([98, 100, 102], [1100, 1000, 910])
    assert fit.demand_at(100) == pytest.approx(1000, rel=0.02)


@pytest.mark.parametrize("p,q", [([100, 100, 100], [1, 2, 3]), ([1], [1]),
                                 ([1, -2], [1, 2]), ([1, 2], [0, 1]), ([1, 2, 3], [1, 2])])
def test_bad_inputs_rejected(p, q):
    with pytest.raises(ValueError):
        fit_constant_elasticity(p, q)
