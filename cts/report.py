"""Text, CSV, and JSON output."""
import csv
import io
import json

from cts import stats
from cts.rules import RULES

LEVELS = ("alert", "watch", "info")


def counts(signals):
    return {level: sum(1 for s in signals if s.severity == level) for level in LEVELS}


def signal_line(s):
    return f"{s.id} {s.severity:<6} {s.family} {s.period}  {s.message}"


def scan_text(signals, period, baseline, n_families):
    c = counts(signals)
    lines = [f"period {period}, baseline {baseline}, {n_families} families"]
    lines += [signal_line(s) for s in signals]
    lines.append(f"signals: {c['alert']} alert, {c['watch']} watch, {c['info']} info")
    return "\n".join(lines) + "\n"


def scan_csv(signals):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["id", "severity", "family", "period", "message"])
    for s in signals:
        w.writerow([s.id, s.severity, s.family, s.period, s.message])
    return buf.getvalue()


def scan_json(signals, period, baseline):
    doc = {
        "period": period,
        "baseline": baseline,
        "signals": [
            {"id": s.id, "severity": s.severity, "family": s.family, "period": s.period,
             "message": s.message, "values": s.values}
            for s in signals
        ],
        "counts": counts(signals),
    }
    return json.dumps(doc, sort_keys=True, indent=2) + "\n"


def rules_text():
    return "\n".join(f"{rid}  {sev:<6} {text}" for rid, sev, text in RULES) + "\n"


def chart_text(family, baseline, rows):
    head = f"{'period':<8} {'count':>6} {'units':>8} {'rate/1000':>10} {'center':>8} {'UCL':>8} {'z':>7}  signals"
    lines = [f"family {family}, baseline {baseline}", head]
    for r in rows:
        z = "-" if r["z"] is None else f"{r['z']:.2f}"
        lines.append(
            f"{r['period']:<8} {r['count']:>6} {r['units']:>8} {stats.per_1000(r['rate']):>10} "
            f"{stats.per_1000(r['center']):>8} {stats.per_1000(r['ucl']):>8} {z:>7}  {' '.join(r['ids'])}".rstrip()
        )
    return "\n".join(lines) + "\n"
