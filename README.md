# High-Precision Bond Pricing Engine

Prices fixed-rate and zero-coupon bonds from a term sheet, solves price back to yield, and reports risk measures. Written in Python with no runtime dependencies outside the standard library.

Built for the Yubi challenge, Problem 1. See [SUBMISSION.md](SUBMISSION.md) for the full write-up and AI assistance log.

## Features

- Clean price, dirty price and accrued interest
- Yield from clean price, using Newton's method kept inside a bisection bracket
- Macaulay duration, modified duration, convexity and DV01
- Coupon frequencies: annual, semi-annual, quarterly and monthly
- Day-count options: 30/360 US, 30E/360, ACT/360, ACT/365F, ACT/ACT
- Month-end and leap-year aware coupon schedules
- Constant-elasticity demand model fitted from price and quantity data

## Quick start

With Docker running:

```bash
git clone https://github.com/SmrSingh/yubi-bond-pricing-engine.git
cd yubi-bond-pricing-engine
docker build -t yubi-bond-engine .
docker run --rm yubi-bond-engine
```

This runs the 56 tests, prices the sample bonds, fits the demo elasticity model and runs the benchmark. On Linux or macOS, `make run` does the same build and run.

Without Docker (Python 3.12):

```bash
# Linux / macOS
python -m pip install -r requirements.txt
export PYTHONPATH=src
python -m pytest -q
python -m bondengine.run
```

```powershell
# Windows PowerShell
python -m pip install -r requirements.txt
$env:PYTHONPATH="src"
python -m pytest -q
python -m bondengine.run
```

## Library usage

Run with `src` on `PYTHONPATH`.

```python
from datetime import date
from bondengine import Bond, DayCount, price_bond, build_plan, yield_from_clean_price

bond = Bond(maturity=date(2031, 12, 4), coupon_rate=0.08,
            frequency=2, day_count=DayCount.D30_360_US)
settle = date(2026, 12, 4)

result = price_bond(bond, settle, 0.07)
print(round(result["clean"], 4))               # 104.1583

plan = build_plan(bond, settle)
print(round(yield_from_clean_price(plan, result["clean"]), 6))  # 0.07
```

Rates and yields are decimals (`0.07` means 7%).

## Pricing your own bonds

Create a JSON file such as `data/my_bonds.json`:

```json
[
  {"id": "MY-BOND", "maturity": "2031-12-04", "coupon_rate": 0.08,
   "frequency": 2, "day_count": "30/360", "yield": 0.07}
]
```

| Field | Required | Meaning | Default |
|---|---|---|---|
| `id` | yes | Label shown in the output | |
| `maturity` | yes | `YYYY-MM-DD` | |
| `coupon_rate` | yes | Annual rate, from 0 up to (not including) 1 | |
| `yield` | yes | Annual yield, compounded at the coupon frequency | |
| `frequency` | no | 1, 2, 4 or 12 | 2 |
| `day_count` | no | `30/360`, `30E/360`, `ACT/360`, `ACT/365F`, `ACT/ACT` | `30/360` |
| `face` | no | Face value | 100 |
| `redemption` | no | Redemption per 100 of face | 100 |

Then, with `src` on `PYTHONPATH`:

```bash
python -m bondengine.run --data data/my_bonds.json --settle 2026-12-04
```

Other options: `--bench N` (benchmark size, default 20000) and `--out DIR` (default `out`). Results are written to `results.json` and `benchmark.json`.

## Pricing method

For `n` remaining cash flows `CF_k` (k = 0 to n-1), annual yield `y` and `f` coupons per year:

```
elapsed = days(previous coupon, settlement) / days(previous coupon, next coupon)
w       = 1 - elapsed
dirty   = sum of CF_k / (1 + y/f) ^ (w + k)
accrued = (annual coupon / f) * elapsed
clean   = dirty - accrued
```

`days()` follows the bond's day-count option.

## Assumptions and limitations

- **Day counts affect only the elapsed fraction of the current coupon period.** Every regular coupon is `rate / f`. As a result, ACT/360, ACT/365F and ACT/ACT give identical prices and accrued interest in this engine. Market conventions that accrue on a 360 or 365 day year will give different figures.
- ISDA ACT/ACT year fractions are available through `DayCount.yearfrac`, but the pricing functions do not use them.
- No business-day adjustment or holiday calendars.
- Stub periods are treated as regular periods, anchored backward from maturity.
- On a coupon date, that coupon belongs to the seller, so accrued interest is zero.
- Fixed coupons only: no callable, puttable, amortising or floating-rate bonds.
- Yields are inputs; there is no market-data feed or yield curve.

## Testing

The 56 tests include property-based tests (Hypothesis) and cover:

- price to yield to price round trips
- price falling as yield rises
- par and zero-coupon cases
- DV01 against a finite difference
- discounting against a 50-digit `Decimal` recomputation
- month-end, leap-year, negative-yield and invalid-input cases

## Performance

Measured in Docker Desktop on a Windows laptop (x86_64), Python 3.12.3, single-threaded, on 20,000 seeded synthetic bonds:

| Operation | p50 | p95 | p99 |
|---|---|---|---|
| Plan + price | 111 µs | 738 µs | 1280 µs |
| Yield solve | 86 µs | 650 µs | 1146 µs |

Throughput was about 2,500 bonds per second (price plus yield solve). Results vary by machine.

## Project layout

```
src/bondengine/
  bond.py         term-sheet model and validation
  daycount.py     day-count conventions
  schedule.py     coupon date generation
  pricing.py      price, accrued, yield solver, risk measures
  elasticity.py   demand elasticity fit
  run.py          demo and benchmark
data/             sample bonds
tests/            unit and property-based tests
```
