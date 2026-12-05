"""Shared test helpers."""
import contextlib
import io
import os
import tempfile
from pathlib import Path

from cts import cli
from cts.data import Row, format_period, parse_period

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
START = parse_period("2025-01")[1]


def series(pairs, family="FAM-T", start="2025-01"):
    """Build monthly Row objects from (complaints, units) pairs."""
    first = parse_period(start)[1]
    return [Row(format_period("M", first + i), first + i, family, c, n, i + 2) for i, (c, n) in enumerate(pairs)]


def idx(period):
    return parse_period(period)[1]


def run_cli(*args):
    """Run the CLI in process. Return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main([str(a) for a in args])
    return code, out.getvalue(), err.getvalue()


class TempCsv:
    """Context manager that writes text to a temporary CSV file and returns its path."""

    def __init__(self, text):
        self.text = text

    def __enter__(self):
        fd, self.path = tempfile.mkstemp(suffix=".csv")
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(self.text)
        return self.path

    def __exit__(self, *exc):
        os.remove(self.path)
