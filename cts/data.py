"""Read and check the complaint counts file."""
import csv
import re
from collections import namedtuple

REQUIRED = ("period", "family", "complaints", "units")
_MONTH = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
_QUARTER = re.compile(r"^(\d{4})-Q([1-4])$")
_INT = re.compile(r"^-?\d+$")

Row = namedtuple("Row", "period index family complaints units line")


class DataError(Exception):
    """An input or usage error. The CLI prints it as CTS090 and exits 2."""

    def __init__(self, text, line=None):
        self.line = line
        super().__init__(f"line {line}: {text}" if line is not None else text)


def parse_period(text):
    """Return (kind, index). kind is 'M' or 'Q'; a higher index is a later period."""
    m = _MONTH.match(text)
    if m:
        return "M", int(m.group(1)) * 12 + int(m.group(2)) - 1
    q = _QUARTER.match(text)
    if q:
        return "Q", int(q.group(1)) * 4 + int(q.group(2)) - 1
    raise ValueError(f"bad period {text!r} (use YYYY-MM or YYYY-Qn)")


def format_period(kind, index):
    """Return the period text for a (kind, index) pair."""
    if kind == "M":
        year, month = divmod(index, 12)
        return f"{year:04d}-{month + 1:02d}"
    year, quarter = divmod(index, 4)
    return f"{year:04d}-Q{quarter + 1}"


def parse_one(text, kind, what):
    """Parse one period argument and check that it has the file's kind."""
    try:
        k, index = parse_period(text.strip())
    except ValueError as exc:
        raise DataError(f"{what}: {exc}") from None
    if k != kind:
        raise DataError(f"{what}: period {text!r} is not the same kind as the file")
    return index


def parse_range(text, kind):
    """Parse 'A:B' into (lo, hi) indexes. Both ends are inclusive."""
    parts = text.split(":")
    if len(parts) != 2:
        raise DataError(f"baseline: {text!r} must be A:B")
    lo = parse_one(parts[0], kind, "baseline")
    hi = parse_one(parts[1], kind, "baseline")
    if lo > hi:
        raise DataError(f"baseline: start {parts[0]} is after end {parts[1]}")
    return lo, hi


def _int(text, name, line):
    if not _INT.match(text):
        raise DataError(f"{name} {text!r} is not an integer", line)
    return int(text)


def read_counts(path):
    """Read COUNTS.csv. Return (kind, {family: [Row, ...] sorted by period})."""
    with open(path, encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        header = next(reader, None)
        names = [h.strip() for h in header] if header else []
        missing = [c for c in REQUIRED if c not in names]
        if missing:
            raise DataError(f"missing column {', '.join(missing)}", 1)
        col = {c: names.index(c) for c in REQUIRED}
        kind = None
        seen = {}
        families = {}
        for line, raw in enumerate(reader, start=2):
            if not raw or all(not v.strip() for v in raw):
                continue
            if len(raw) < len(names):
                raw = raw + [""] * (len(names) - len(raw))
            period = raw[col["period"]].strip()
            family = raw[col["family"]].strip()
            try:
                k, index = parse_period(period)
            except ValueError as exc:
                raise DataError(str(exc), line) from None
            if kind is None:
                kind = k
            elif k != kind:
                raise DataError(f"period {period} mixes monthly and quarterly periods", line)
            if not 1 <= len(family) <= 40:
                raise DataError("family must be 1 to 40 characters", line)
            complaints = _int(raw[col["complaints"]].strip(), "complaints", line)
            if complaints < 0:
                raise DataError(f"complaints {complaints} is negative", line)
            units = _int(raw[col["units"]].strip(), "units", line)
            if units <= 0:
                raise DataError(f"units {units} must be > 0", line)
            key = (period, family)
            if key in seen:
                raise DataError(f"duplicate period,family {period},{family} (first on line {seen[key]})", line)
            seen[key] = line
            families.setdefault(family, []).append(Row(period, index, family, complaints, units, line))
    if not families:
        raise DataError("no data rows", 1)
    for family, rows in families.items():
        rows.sort(key=lambda r: r.index)
        for prev, cur in zip(rows, rows[1:]):
            if cur.index != prev.index + 1:
                gap = format_period(kind, prev.index + 1)
                raise DataError(f"family {family} has no row for {gap} (period gap)", cur.line)
    return kind, families
