# Problem 1 – High-Precision Bond Pricing Engine

**Candidate Name:** Smriti Singh
**Institution & Roll Identifier:** Vellore Institute of Technology (23BAI11385)
**GitHub Repository Link:** https://github.com/SmrSingh/yubi-bond-pricing-engine
**Target Commit Hash:** 0b08b59b211850ee17f2106c58bdeaacbf6b0be2

## 1. Problem Definition
Price fixed-income instruments deterministically from term-sheet data: coupon schedules, day-count fractions, accrued interest, clean/dirty price, yield, risk measures, and the price elasticity of demand, with provable correctness on unseen inputs.

## 2. Solution Approach with Use Case
1. User supplies a term sheet (maturity, coupon, frequency, day count) plus settlement date and a yield, or a clean price.
2. Engine validates the term sheet and builds the cash-flow plan.
3. Engine returns clean/dirty price, accrued, Macaulay/modified duration, convexity, DV01, or inverts price to yield.
4. Observed (price, quantity) order data yields a demand elasticity and revenue sensitivity to price moves.

Trade-offs: float64 core with Decimal used only for quoting and as an independent test oracle (chosen for speed; Decimal parity error within 1e-12 relative). Stdlib only (no NumPy): zero dependency risk, simple reproducibility. Constant-elasticity demand: identifiable with few points and interpretable, but cannot capture kinked demand.

## 3. User Interface
CLI (`make run`) prints a pricing table and writes `out/results.json` and `out/benchmark.json`.

## 4. System Architecture & Technical Approach
Dirty price: P = Σ CFₖ·(1+y/f)^-(w+k), w = 1 − DC(prev,settle)/DC(prev,next). Accrued = (C/f)·(1−w); ACT/360 and ACT/365F coupons and accrued use actual days/basis. Clean = dirty − accrued. Coupon dates are generated backward from maturity, each computed from the anchor (no day drift), with end-of-month roll when maturity is a month-end.

Yield solver: Newton's method kept inside a bisection bracket. Price is strictly decreasing in y, so a root is bracketed and convergence is guaranteed. Convexity is computed analytically; DV01 = ModDur·P·1e-4.

Elasticity: ln Q = a + e·ln P by OLS (e = d lnQ / d lnP); revenue change = r^(1+e) − 1 for price ratio r.

Frozen dataclasses and pure functions give determinism and thread safety by construction.

## 5. Invariants, Concurrency & Edge Conditions
Invariants (tested, including 300-example Hypothesis runs per property):
- price(yield(price)) = price within 1e-8
- price strictly decreasing in yield
- par bond on a coupon date at y = coupon gives clean = 100, accrued = 0, for 30/360, 30E/360, ACT/ACT and 4 frequencies
- zero-coupon closed form
- cash flows sum to term sheet
- convexity > 0
- analytic DV01 equals finite difference (rel 1e-6)
- float price equals 50-digit Decimal recomputation (rel 1e-12)
- identical outputs across 50 repeated runs, and threaded equals serial
- published Excel PRICE/YIELD examples

Edge cases: leap day and Feb-29 maturity, month-end rolls, 30/360 end-of-February rules, ISDA ACT/ACT year-split reference example, negative yields, yield ≤ −f rejected, matured bonds, infeasible prices, 70-year tenor, malformed term sheets, unidentified elasticity (constant price).

Concurrency: no shared mutable state, so bonds can be priced in parallel safely.

## 6. Empirical Benchmarks
Environment: Python 3.12.3 in Docker Desktop on a Windows laptop (x86_64), single-threaded, 20,000 seeded (seed 42) synthetic out-of-sample bonds (about half zero-coupon, the rest 1–14%; random frequency and day count; tenor 60 days to about 30 years; yields −0.5% to 18%).

| Operation | p50 | p95 | p99 |
|---|---|---|---|
| Plan + price | 159 µs | 1035 µs | 1861 µs |
| Yield solve | 111 µs | 828 µs | 1315 µs |

Throughput: 1,040 to 2,019 bonds/s (price + yield solve, range of three runs), single-threaded. Percentiles are from one of them. Max round-trip error 1.5e-12.

## 7. Trade-Off Analysis & Scalability Limits
- Float vs Decimal: speed over bit-exact arithmetic; parity verified against Decimal.
- No business-day or holiday calendars; stubs treated as regular periods (documented; a calendar interface is the next extension).
- At 10× (about 18k bonds/s needed): the bottleneck is Python per-cash-flow loops and schedule rebuilds. Remediation: cache plans per (maturity, frequency, day count, settle), vectorize with NumPy across bonds, shard across processes, or move the hot path to Rust.
- Market-data ingestion is out of scope; yields are inputs.

## 8. AI Assistance Audit Log
Tools: Anthropic Claude, for design, code, test generation, review and troubleshooting.

Flaw in AI-generated code: ACT/360, ACT/365F and ACT/ACT gave identical prices. Diagnosis (found by Claude when re-reading the code): every coupon was rate/f and accrued used only the actual-day ratio, so the 360/365 basis never applied. All 56 tests passed because none compared these conventions. Fix (by Claude): basis-dependent coupons and accrued, with tests for exact values.

My checks: I built and tested the project in Docker, resolved a build timeout with Claude's guidance, replaced an unreproduced 6,600 bonds/s claim with my own benchmarks, and ran the day-count fix on a 183-day period: ACT/360 gave 4.0667 and ACT/365F 4.0110, matching 100 x 0.08 x 183 / basis.
