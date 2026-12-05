import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.helpers import ROOT, SAMPLES, run_cli

GEN = ROOT / "tools" / "gen_samples.py"
FILES = ("counts.csv", "quarterly.csv", "bad_gap.csv")
PLANTED = [
    ("CTS001", "alert", "FAM-B"),
    ("CTS002", "alert", "FAM-B"),
    ("CTS003", "watch", "FAM-C"),
    ("CTS004", "watch", "FAM-D"),
    ("CTS006", "info", "FAM-E"),
]


def generate(outdir):
    subprocess.run([sys.executable, str(GEN), str(outdir)], check=True)


class SamplesTest(unittest.TestCase):
    def test_generator_deterministic(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            generate(a)
            generate(b)
            for name in FILES:
                self.assertEqual((Path(a) / name).read_bytes(), (Path(b) / name).read_bytes(), name)

    def test_committed_samples_match_generator(self):
        # Text mode: git may change LF to CRLF at checkout.
        with tempfile.TemporaryDirectory() as d:
            generate(d)
            for name in FILES:
                fresh = (Path(d) / name).read_text(encoding="utf-8")
                committed = (SAMPLES / name).read_text(encoding="utf-8")
                self.assertEqual(fresh, committed, name)

    def test_demo_signals_equal_planted(self):
        code, out, _ = run_cli("scan", SAMPLES / "counts.csv", "--baseline", "2025-01:2025-12")
        self.assertEqual(code, 1)
        lines = out.splitlines()
        self.assertEqual(lines[0], "period 2026-10, baseline 2025-01:2025-12, 5 families")
        self.assertEqual(lines[-1], "signals: 2 alert, 2 watch, 1 info")
        got = [tuple(ln.split()[:3]) for ln in lines[1:-1]]
        self.assertEqual(got, PLANTED)
        self.assertTrue(all(ln.split()[3] == "2026-10" for ln in lines[1:-1]))


if __name__ == "__main__":
    unittest.main()
