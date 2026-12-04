"""End-to-end demo: price sample bonds, verify invariants, fit elasticity,
benchmark on seeded synthetic out-of-sample bonds. No wall-clock dependence in
pricing; the settlement date is an explicit input."""
from __future__ import annotations
import argparse, json, platform, random, sys, time
from datetime import date, timedelta
from pathlib import Path
from .bond import Bond
from .daycount import DayCount
from .pricing import (build_plan, dirty_price, yield_from_clean_price,
                      risk_measures, quote)
from .elasticity import fit_constant_elasticity


def _pct(sorted_ns, q):
    return sorted_ns[min(len(sorted_ns) - 1, int(q * len(sorted_ns)))] / 1e3  # us


def synth_bonds(n: int, settle: date, seed: int):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        out.append((Bond(
            maturity=settle + timedelta(days=rng.randint(60, 365 * 30)),
            coupon_rate=rng.choice([0.0, rng.uniform(0.01, 0.14)]),
            frequency=rng.choice([1, 2, 4, 12]),
            day_count=rng.choice(list(DayCount))),
            rng.uniform(-0.005, 0.18)))
    return out


def benchmark(n: int, settle: date, seed: int = 42) -> dict:
    data = synth_bonds(n, settle, seed)
    lat_price, lat_yield, max_rt = [], [], 0.0
    t_all = time.perf_counter()
    for bond, y in data:
        t0 = time.perf_counter_ns()
        plan = build_plan(bond, settle)
        clean = dirty_price(plan, y) - plan.accrued
        t1 = time.perf_counter_ns()
        y2 = yield_from_clean_price(plan, clean)
        t2 = time.perf_counter_ns()
        lat_price.append(t1 - t0)
        lat_yield.append(t2 - t1)
        max_rt = max(max_rt, abs(dirty_price(plan, y2) - plan.accrued - clean))
    wall = time.perf_counter() - t_all
    lat_price.sort(); lat_yield.sort()
    return {
        "n_bonds": n, "seed": seed, "settle": settle.isoformat(),
        "python": platform.python_version(), "machine": platform.machine(),
        "price_us": {"p50": _pct(lat_price, .5), "p95": _pct(lat_price, .95),
                     "p99": _pct(lat_price, .99)},
        "yield_solve_us": {"p50": _pct(lat_yield, .5), "p95": _pct(lat_yield, .95),
                           "p99": _pct(lat_yield, .99)},
        "throughput_price_plus_solve_per_sec": n / wall,
        "max_price_roundtrip_abs_error": max_rt,
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/sample_bonds.json")
    ap.add_argument("--settle", default="2026-12-04")
    ap.add_argument("--bench", type=int, default=20000)
    ap.add_argument("--out", default="out")
    a = ap.parse_args(argv)
    settle = date.fromisoformat(a.settle)
    rows = []
    print(f"Settlement {settle}\n{'id':<12}{'clean':>12}{'accrued':>11}{'dirty':>12}"
          f"{'mod.dur':>9}{'convex':>9}{'dv01':>9}{'y(re-solved)':>14}")
    for rec in json.loads(Path(a.data).read_text()):
        b, y = Bond.from_dict(rec), float(rec["yield"])
        plan = build_plan(b, settle)
        d = dirty_price(plan, y)
        clean = d - plan.accrued
        r = risk_measures(plan, y)
        y2 = yield_from_clean_price(plan, clean)
        assert abs(y2 - y) < 1e-10, f"round-trip failed for {rec['id']}"
        rows.append({"id": rec["id"], "clean": str(quote(clean)),
                     "accrued": str(quote(plan.accrued)), "dirty": str(quote(d)),
                     "yield": y, **{k: round(v, 6) for k, v in r.items()}})
        print(f"{rec['id']:<12}{quote(clean, 4):>12}{quote(plan.accrued, 4):>11}"
              f"{quote(d, 4):>12}{r['modified_duration']:>9.3f}{r['convexity']:>9.2f}"
              f"{r['dv01']:>9.4f}{y2:>14.8f}")
    fit = fit_constant_elasticity([98, 99, 100, 101, 102], [1210, 1100, 1000, 905, 820])
    print(f"\nDemand elasticity (demo fit): e={fit.elasticity:.3f} r2={fit.r2:.4f}; "
          f"+1% price -> {fit.revenue_change_pct(1):+.3f}% revenue")
    bench = benchmark(a.bench, settle)
    print(f"\nBenchmark n={bench['n_bonds']}: price p50/p95/p99 = "
          f"{bench['price_us']['p50']:.1f}/{bench['price_us']['p95']:.1f}/"
          f"{bench['price_us']['p99']:.1f} us; throughput "
          f"{bench['throughput_price_plus_solve_per_sec']:.0f} bonds/s "
          f"(price+yield solve); max round-trip err {bench['max_price_roundtrip_abs_error']:.2e}")
    out = Path(a.out); out.mkdir(exist_ok=True)
    (out / "results.json").write_text(json.dumps(rows, indent=2))
    (out / "benchmark.json").write_text(json.dumps(bench, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
