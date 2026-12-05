"""Command line: scan, chart, rules."""
import argparse
import sys

from cts import report, rules, svg
from cts.data import DataError, format_period, parse_one, parse_range, read_counts


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise DataError(f"usage: {message}")


def _parser():
    p = _Parser(prog="python -m cts", description="Flag statistical signals in complaint rates.")
    sub = p.add_subparsers(dest="cmd", required=True, parser_class=_Parser)
    s = sub.add_parser("scan", help="scan families for signals in one period")
    s.add_argument("counts")
    s.add_argument("--baseline", required=True)
    s.add_argument("--period")
    s.add_argument("--family")
    s.add_argument("--alpha", type=float, default=0.05)
    s.add_argument("--run-length", type=int, default=9)
    s.add_argument("--format", choices=("text", "csv", "json"), default="text")
    c = sub.add_parser("chart", help="print the u-chart of one family")
    c.add_argument("counts")
    c.add_argument("--family", required=True)
    c.add_argument("--baseline", required=True)
    c.add_argument("--format", choices=("text", "svg"), default="text")
    c.add_argument("--out")
    sub.add_parser("rules", help="print the rule table")
    return p


def _load(path, baseline_text, family):
    try:
        kind, families = read_counts(path)
    except OSError as exc:
        raise DataError(f"cannot read {path}: {exc.strerror}") from None
    baseline = parse_range(baseline_text, kind)
    lo, hi = baseline
    if not any(lo <= r.index <= hi for rows in families.values() for r in rows):
        raise DataError(f"baseline {baseline_text} has no rows")
    if family is not None and family not in families:
        raise DataError(f"family {family!r} is not in the file")
    return kind, families, baseline


def _scan(a):
    if not 0 < a.alpha < 0.5:
        raise DataError(f"--alpha {a.alpha:g} must be in (0, 0.5)")
    if not 7 <= a.run_length <= 12:
        raise DataError(f"--run-length {a.run_length} must be 7 to 12")
    kind, families, baseline = _load(a.counts, a.baseline, a.family)
    if a.period:
        scan_index = parse_one(a.period, kind, "period")
    else:
        scan_index = max(r.index for rows in families.values() for r in rows)
    period = format_period(kind, scan_index)
    names = [a.family] if a.family else sorted(families)
    names = [f for f in names if any(r.index == scan_index for r in families[f])]
    if not names:
        raise DataError(f"period {period} has no rows")
    signals = []
    for f in names:
        signals += rules.evaluate(f, families[f], baseline, scan_index, a.alpha, a.run_length)
    signals.sort(key=lambda s: (s.family, s.id))
    if a.format == "json":
        sys.stdout.write(report.scan_json(signals, period, a.baseline))
    elif a.format == "csv":
        sys.stdout.write(report.scan_csv(signals))
    else:
        sys.stdout.write(report.scan_text(signals, period, a.baseline, len(names)))
    return 1 if any(s.severity == "alert" for s in signals) else 0


def _chart(a):
    kind, families, baseline = _load(a.counts, a.baseline, a.family)
    rows = rules.chart_rows(families[a.family], baseline)
    if a.format == "svg":
        text = svg.render(a.family, a.baseline, rows)
    else:
        text = report.chart_text(a.family, a.baseline, rows)
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)
    return 0


def main(argv=None):
    try:
        a = _parser().parse_args(argv)
        if a.cmd == "scan":
            return _scan(a)
        if a.cmd == "chart":
            return _chart(a)
        sys.stdout.write(report.rules_text())
        return 0
    except DataError as exc:
        print(f"CTS090 {exc}", file=sys.stderr)
        return 2
