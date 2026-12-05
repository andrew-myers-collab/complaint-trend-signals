# complaint-trend-signals

[![ci](https://github.com/andrew-myers-collab/complaint-trend-signals/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/complaint-trend-signals/actions/workflows/ci.yml)

## Problem

Complaint counts go up and down every month. A quality or post-market surveillance team can miss a real increase or spend time on a random one. This tool reads complaint counts and a units denominator per product family and period. It calculates the complaint rate and compares each family with a baseline. It flags statistical signals with an exact one-sided Poisson test and u-chart rules. Each signal has an ID, a severity, and the numbers behind it. Python 3, standard library only.

A signal is a prompt for a person to look, not a decision.

## Quick start

```
python tools/gen_samples.py
python -m cts scan samples/counts.csv --baseline 2025-01:2025-12
python -m cts chart samples/counts.csv --family FAM-B --baseline 2025-01:2025-12
python -m cts chart samples/counts.csv --family FAM-B --baseline 2025-01:2025-12 --format svg --out fam-b.svg
python -m cts rules
python -m unittest discover -s tests -t .
```

Commands:

- `scan COUNTS.csv --baseline A:B [--period P] [--family F] [--alpha 0.05] [--run-length 9] [--format text|csv|json]`. The default period is the newest period in the file. Exit 0 = no `alert`; 1 = at least one `alert`; 2 = usage or input error (`CTS090`).
- `chart COUNTS.csv --family F --baseline A:B [--format text|svg] [--out FILE]`. One row per period: period, count, units, rate per 1000, center, UCL, z, signal IDs. The signal IDs column shows the signals that fire when that row is the scan period (CTS008 is left out). Exit 0, or 2.
- `rules` prints the rule table. Exit 0.

In a scheduled job, `scan --format json` exits 1 when an `alert` exists, so the job fails.

## Input format

`COUNTS.csv`, UTF-8, header required, extra columns ignored.

| column | rule |
|---|---|
| `period` | `YYYY-MM` (monthly) or `YYYY-Qn` (quarterly). One file uses one kind. |
| `family` | text, 1 to 40 characters |
| `complaints` | integer >= 0 |
| `units` | integer > 0, the denominator |

```
period,family,complaints,units
2025-01,FAM-A,3,12000
2025-01,FAM-B,4,9500
```

The denominator (units sold, shipped, or in use) is your choice. Use the same kind for all periods.

Data checks stop the run with exit 2 and `CTS090 line N: text`: missing column, bad period format, mixed period kinds, negative or non-integer count, `units <= 0`, duplicate `period,family`, a missing period inside a family's range, a baseline range with no rows, and `--alpha` outside (0, 0.5).

## Rule table

For one family: baseline set B = rows with period in the baseline range (inclusive). `c_B` = sum of complaints in B, `n_B` = sum of units in B, `u0 = c_B / n_B`. For period i: `u_i = c_i / n_i`, `e_i = u0 * n_i`, `sigma_i = sqrt(u0 / n_i)`, `z_i = (u_i - u0) / sigma_i`.

| ID | Severity | Fires when (scan period s) |
|---|---|---|
| CTS001 | alert | `c_s > e_s` and `P(X >= c_s \| e_s) < alpha`, with `P(X >= c \| e) = 1 - sum_{k=0}^{c-1} exp(-e) e^k / k!` |
| CTS002 | alert | `u_s > UCL_s = u0 + 3 sigma_s` (same as `z_s > 3`). `LCL = max(0, u0 - 3 sigma)`; a point below LCL fires nothing. |
| CTS003 | watch | The run of consecutive `z_i > 0` that ends at s has length >= `--run-length` (default 9, range 7 to 12). Baseline periods count. |
| CTS004 | watch | 6 consecutive periods ending at s with strictly rising `u_i` (5 rises) |
| CTS005 | watch | 2 of the last 3 periods ending at s have `z_i > 2` |
| CTS006 | info | `e_s < 1`. CTS002 to CTS005 are not evaluated for that family. CTS001 still runs. |
| CTS007 | info | Baseline has fewer than 6 periods, or `c_B = 0`. With `c_B = 0` no rate rule runs; choose a longer baseline. |
| CTS008 | info | The scan period is inside the baseline range |
| CTS090 | error | Usage or input error, exit 2 |

Signals sort by family, then ID.

## Sample output

Real output of `python -m cts scan samples/counts.csv --baseline 2025-01:2025-12` (exit 1):

```
period 2026-10, baseline 2025-01:2025-12, 5 families
CTS001 alert  FAM-B 2026-10  12 complaints, expected 3.89, p=0.0007288 (alpha 0.05)
CTS002 alert  FAM-B 2026-10  rate 1.200 per 1000 above UCL 0.981 (z=4.11)
CTS003 watch  FAM-C 2026-10  9 periods in a row above center (run length 9)
CTS004 watch  FAM-D 2026-10  6 periods of rising rate (5 rises): 0.800, 0.900, 1.000, 1.200, 1.300, 1.400
CTS006 info   FAM-E 2026-10  expected 0.15 is below 1; chart rules CTS002 to CTS005 not evaluated
signals: 2 alert, 2 watch, 1 info
```

Last rows of `python -m cts chart samples/counts.csv --family FAM-B --baseline 2025-01:2025-12`:

```
period    count    units  rate/1000   center      UCL       z  signals
2026-08       1     5616      0.178    0.389    1.179   -0.80
2026-09       6    12697      0.473    0.389    0.915    0.48
2026-10      12    10000      1.200    0.389    0.981    4.11  CTS001 CTS002
```

The sample file has these planted effects: FAM-A stable; FAM-B jump in 2026-10; FAM-C nine periods slightly above center; FAM-D six rising rates; FAM-E very small units (expected count below 1). `samples/quarterly.csv` has no signal with baseline `2024-Q1:2025-Q2`. `samples/bad_gap.csv` has one missing month and exits 2.

## Design notes

- **Why an exact Poisson test.** Monthly complaint counts are often small. A normal approximation is poor below about 10 expected events. The exact tail is cheap: the terms are calculated in log space with `math.lgamma` and summed in ascending k, so `e = 500` does not overflow.
- **Why a u-chart with varying n.** Units change each month. A fixed limit would flag a high rate on a small month that is only noise. `UCL_i = u0 + 3 sqrt(u0 / n_i)` widens for small months and narrows for large months. `u0` comes from the sums `c_B / n_B`, not from the mean of the monthly rates, so small months do not get too much weight.
- **Why rises only.** The question is "did complaints increase?". A fall below LCL or a falling trend is not flagged. CTS003 counts only runs above center, and CTS004 counts only rises.
- **Run tests.** The run of 9, the 6-point trend, and the 2-of-3 beyond 2 sigma follow the Shewhart chart tests for special causes in ISO 7870-2:2023 (Control charts, Part 2, Edition 2). No text is copied from the standard.
- **Determinism.** No clock and no random values in the tool. The sample generator uses `random.Random(83)`. Floats print with a fixed format; JSON keys are sorted.
- CTS004 compares rates with integer cross products (`c_b * n_a > c_a * n_b`), so float rounding cannot change the result.

## Limits

- No adjustment for multiple comparisons across families. With many families and `alpha = 0.05`, some CTS001 signals will be false positives.
- No seasonality model. A seasonal peak can fire a signal.
- The baseline choice drives everything. A baseline that contains a past increase hides a new one. A short or zero-complaint baseline gives CTS007.
- Small counts: when the expected count is below 1, the chart rules do not run (CTS006). The Poisson test then has little power.
- Not in scope: reportability or trend-report decisions, complaint coding, root cause, CUSUM or EWMA charts, Bayesian or negative binomial models, free-text analysis, network or database connections.
- The tool does not claim conformity with EU MDR 2017/745 Article 88, ISO/TR 20416:2020, or any regulation. It calculates the listed signals. It does not decide what is a statistically significant increase under any regulation, and it does not close a signal.

A person decides what a signal means. A signal is a prompt for a person to look, not a decision.

## Layout

```
cts/        data.py (read and check), stats.py (Poisson, chart math), rules.py, report.py, svg.py, cli.py
tools/      gen_samples.py (deterministic synthetic data)
samples/    counts.csv, quarterly.csv, bad_gap.csv
tests/      unittest suite
```

All data is synthetic. The families, counts, and units are invented and do not describe any real product.
