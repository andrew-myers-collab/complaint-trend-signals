"""Signal rules for one family."""
from dataclasses import dataclass, field

from cts import stats

# ID, severity, one line.
RULES = [
    ("CTS001", "alert", "Exact one-sided Poisson test: c > e and P(X >= c | e) < alpha in the scan period"),
    ("CTS002", "alert", "u-chart point above UCL = u0 + 3*sqrt(u0/n) (z > 3) in the scan period"),
    ("CTS003", "watch", "Run of consecutive z > 0 ending at the scan period has length >= run length (default 9)"),
    ("CTS004", "watch", "6 consecutive periods ending at the scan period with strictly rising rate (5 rises)"),
    ("CTS005", "watch", "2 of the last 3 periods (ending at the scan period) have z > 2"),
    ("CTS006", "info", "Expected count e < 1 in the scan period; CTS002 to CTS005 not evaluated"),
    ("CTS007", "info", "Baseline has fewer than 6 periods, or zero complaints (then no rate rule runs)"),
    ("CTS008", "info", "Scan period is inside the baseline range"),
    ("CTS090", "error", "Usage or input error (exit 2)"),
]
SEVERITY = {rid: sev for rid, sev, _ in RULES}


@dataclass(frozen=True)
class Signal:
    id: str
    severity: str
    family: str
    period: str
    message: str
    values: dict = field(default_factory=dict, compare=False, hash=False)


def _num(x):
    """Round a float to 6 significant digits so JSON output is stable and short."""
    return float(f"{x:.6g}")


def evaluate(family, rows, baseline, scan_index, alpha=0.05, run_length=9):
    """Return the signals for one family at the scan period, sorted by ID.

    rows: Row list for the family, sorted and without gaps.
    baseline: (lo, hi) period indexes, inclusive.
    """
    by_index = {r.index: r for r in rows}
    scan = by_index.get(scan_index)
    if scan is None:
        return []
    out = []

    def add(rid, message, values):
        out.append(Signal(rid, SEVERITY[rid], family, scan.period, message, values))

    lo, hi = baseline
    base = [r for r in rows if lo <= r.index <= hi]
    c_b = sum(r.complaints for r in base)
    n_b = sum(r.units for r in base)

    if lo <= scan_index <= hi:
        add("CTS008", f"scan period {scan.period} is inside the baseline range", {})
    if c_b == 0:
        add("CTS007", f"baseline has {len(base)} periods and 0 complaints; no rate rule run; "
                      "choose a longer baseline", {"baseline_complaints": 0, "baseline_periods": len(base)})
        return sorted(out, key=lambda s: s.id)
    if len(base) < 6:
        add("CTS007", f"baseline has {len(base)} periods (fewer than 6); limits are uncertain",
            {"baseline_complaints": c_b, "baseline_periods": len(base)})

    u0 = c_b / n_b
    c, n = scan.complaints, scan.units
    e = u0 * n
    p = stats.poisson_upper_tail(c, e)
    if c > e and p < alpha:
        add("CTS001", f"{c} complaints, expected {e:.2f}, p={p:.4g} (alpha {alpha:g})",
            {"alpha": alpha, "complaints": c, "expected": _num(e), "p_value": _num(p)})

    if e < 1:
        add("CTS006", f"expected {e:.2f} is below 1; chart rules CTS002 to CTS005 not evaluated",
            {"expected": _num(e)})
        return sorted(out, key=lambda s: s.id)

    z = {r.index: stats.z_score(r.complaints, r.units, u0) for r in rows if r.index <= scan_index}
    zs = z[scan_index]

    if zs > 3:
        add("CTS002", f"rate {stats.per_1000(c / n)} per 1000 above UCL {stats.per_1000(stats.ucl(u0, n))} "
                      f"(z={zs:.2f})",
            {"rate_per_1000": _num(1000 * c / n), "ucl_per_1000": _num(1000 * stats.ucl(u0, n)), "z": _num(zs)})

    run, i = 0, scan_index
    while i in z and z[i] > 0:
        run += 1
        i -= 1
    if run >= run_length:
        add("CTS003", f"{run} periods in a row above center (run length {run_length})",
            {"run": run, "run_length": run_length})

    window = [by_index.get(scan_index - k) for k in range(5, -1, -1)]
    # Compare c_b/n_b > c_a/n_a with integers so no float error can change the result.
    if all(window) and all(b.complaints * a.units > a.complaints * b.units for a, b in zip(window, window[1:])):
        add("CTS004", "6 periods of rising rate (5 rises): "
                      + ", ".join(stats.per_1000(w.complaints / w.units) for w in window),
            {"rates_per_1000": [_num(1000 * w.complaints / w.units) for w in window]})

    last3 = [z[j] for j in range(scan_index - 2, scan_index + 1) if j in z]
    if sum(1 for v in last3 if v > 2) >= 2:
        add("CTS005", "2 of last 3 periods above 2 sigma (z=" + ", ".join(f"{v:.2f}" for v in last3) + ")",
            {"z_values": [_num(v) for v in last3]})

    return sorted(out, key=lambda s: s.id)


def chart_rows(rows, baseline, alpha=0.05, run_length=9):
    """Return one dict per period with the chart numbers and the signal IDs at that period."""
    lo, hi = baseline
    base = [r for r in rows if lo <= r.index <= hi]
    c_b = sum(r.complaints for r in base)
    n_b = sum(r.units for r in base)
    u0 = c_b / n_b if n_b else 0.0
    result = []
    for r in rows:
        ids = [s.id for s in evaluate(r.family, rows, baseline, r.index, alpha, run_length) if s.id != "CTS008"]
        result.append({
            "period": r.period,
            "count": r.complaints,
            "units": r.units,
            "rate": r.complaints / r.units,
            "center": u0,
            "ucl": stats.ucl(u0, r.units),
            "z": stats.z_score(r.complaints, r.units, u0) if u0 > 0 else None,
            "ids": ids,
        })
    return result
