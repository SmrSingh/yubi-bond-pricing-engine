# Yubi Challenge: Problem 1, High-Precision Bond Pricing Engine

## Run (one command, ~10 seconds)
```
make run          # Docker: builds, runs 56 tests, prices sample bonds, benchmarks
make local        # no Docker, Python 3.12
```

## Execution flow
`data/sample_bonds.json` -> `Bond` (validated term sheet) -> `schedule` (backward,
end-of-month-aware coupon dates) -> `build_plan` (cash flows + accrued, day-count aware)
-> `dirty_price` / `yield_from_clean_price` / `risk_measures` -> `out/results.json`,
`out/benchmark.json`.

## Layout
- `src/bondengine/daycount.py`  30/360 US, 30E/360, ACT/360, ACT/365F, ACT/ACT (ISDA)
- `src/bondengine/schedule.py`  coupon schedule, EOM and leap-year handling
- `src/bondengine/pricing.py`   price, accrued, safeguarded-Newton yield solver, duration/convexity/DV01
- `src/bondengine/elasticity.py` constant-elasticity demand fit (log-log OLS)
- `src/bondengine/run.py`       demo + seeded benchmark
- `tests/`                      unit, edge-case and property-based invariant tests (Hypothesis)

Pure standard library at runtime; only pytest/hypothesis (pinned) for tests.
Settlement date is an explicit input; no clock or randomness in pricing.
