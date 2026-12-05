"""Write the synthetic sample files. Deterministic: seeded random.Random(83), no clock.

Usage: python tools/gen_samples.py [OUTDIR]   (default: samples/ next to this folder)

Baseline periods get seeded Poisson noise. Later periods get counts set from target
z values against the real baseline rate, so each planted effect is certain.
"""
import math
import random
import sys
from pathlib import Path

MONTHS = [f"{y}-{m:02d}" for y in (2025, 2026) for m in range(1, 13)][:22]  # 2025-01 .. 2026-10
QUARTERS = [f"{y}-Q{q}" for y in (2024, 2025, 2026) for q in range(1, 5)][:10]  # 2024-Q1 .. 2026-Q2


def poisson(rng, lam):
    """Knuth Poisson sampler (small lam only)."""
    limit, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


def from_z(u0, n, z):
    """Count that puts the rate near z sigma from u0 for n units."""
    e = u0 * n
    return max(0, round(e + z * math.sqrt(e)))


def family_rows(rng, rate, n_base, targets, lo=5000, hi=15000):
    """Return [(complaints, units)]: n_base noisy baseline periods, then one per target z."""
    rows = []
    for _ in range(n_base):
        n = rng.randint(lo, hi)
        rows.append((poisson(rng, rate * n), n))
    u0 = sum(c for c, _ in rows) / sum(n for _, n in rows)
    for z in targets:
        n = rng.randint(lo, hi)
        rows.append((from_z(u0, n, z), n))
    return rows, u0


def monthly(rng):
    out = {}
    # FAM-A: stable, alternates around center, ends below center.
    out["FAM-A"], _ = family_rows(rng, 0.0008, 12, [0.6, -0.6, 0.8, -0.5, 0.5, -0.9, 0.7, -0.5, 0.6, -0.6])
    # FAM-B: stable, then a jump in 2026-10 (set by hand: 12 complaints on 10000 units).
    rows, _ = family_rows(rng, 0.0004, 12, [0.8, -0.8, 0.6, -0.7, 0.9, -0.6, 0.7, -0.8, 0.6, -0.8])
    rows[-1] = (12, 10000)
    out["FAM-B"] = rows
    # FAM-C: below center in 2026-01, then 9 periods slightly above center (0.6 to 1.2 sigma).
    out["FAM-C"], _ = family_rows(rng, 0.001, 12, [-1.0, 0.8, 1.1, 0.7, 1.2, 0.9, 0.6, 1.0, 0.7, 1.1])
    # FAM-D: 6 strictly rising rates at fixed units, last z about 1 (CTS001 stays quiet).
    rows, u0 = family_rows(rng, 0.001, 12, [0.5, -0.7, 0.6, -0.8])
    rows += [(from_z(u0, 10000, z), 10000) for z in (-1.0, -0.6, -0.2, 0.2, 0.6, 1.0)]
    out["FAM-D"] = rows
    # FAM-E: about 200 units per month, so e < 1. Counts set by hand.
    units = [rng.randint(180, 220) for _ in MONTHS]
    counts = [0] * len(MONTHS)
    counts[2] = counts[7] = counts[15] = 1  # 2025-03, 2025-08, 2026-04
    out["FAM-E"] = list(zip(counts, units))
    return out


def write_csv(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("period,family,complaints,units\n")
        for r in rows:
            fh.write(",".join(str(v) for v in r) + "\n")


def main(argv):
    outdir = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent / "samples"
    outdir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(83)
    fams = monthly(rng)
    rows = [(p, f, *fams[f][i]) for i, p in enumerate(MONTHS) for f in sorted(fams)]
    write_csv(outdir / "counts.csv", rows)
    # Quarterly: one stable family; baseline 2024-Q1:2025-Q2 (6 quarters), ends below center.
    q, _ = family_rows(rng, 0.0005, 6, [0.6, -0.5, 0.7, -0.6], 30000, 45000)
    write_csv(outdir / "quarterly.csv", [(p, "FAM-Q", *q[i]) for i, p in enumerate(QUARTERS)])
    # Gap: FAM-A has no row for 2025-04.
    gap = [(p, "FAM-A", *fams["FAM-A"][i]) for i, p in enumerate(MONTHS[:6]) if p != "2025-04"]
    write_csv(outdir / "bad_gap.csv", gap)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
