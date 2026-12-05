import unittest

from cts.rules import evaluate
from tests.helpers import idx, series

N = 10000  # units per period; baseline rate 0.001 gives e = 10, sigma of the count = 3.16
BASE = [(10, N)] * 12  # 2025-01 .. 2025-12, u0 = 0.001
B = (idx("2025-01"), idx("2025-12"))


def ids(pairs, baseline=B, run_length=9, alpha=0.05):
    rows = series(pairs)
    scan = rows[-1].index
    return [s.id for s in evaluate("FAM-T", rows, baseline, scan, alpha, run_length)]


def tail(*counts):
    return BASE + [(c, N) for c in counts]


class RulesTest(unittest.TestCase):
    # CTS001: P(X >= 20 | 10) = 0.0035; P(X >= 14 | 10) = 0.136.
    def test_cts001_fires(self):
        self.assertIn("CTS001", ids(tail(9, 20)))

    def test_cts001_quiet(self):
        self.assertNotIn("CTS001", ids(tail(9, 14)))
        self.assertNotIn("CTS001", ids(tail(9, 5)))

    # CTS002: c = 21 gives z = 3.48; c = 19 gives z = 2.85.
    def test_cts002_fires(self):
        self.assertIn("CTS002", ids(tail(9, 21)))

    def test_cts002_quiet(self):
        self.assertNotIn("CTS002", ids(tail(9, 19)))

    def test_cts003_fires(self):
        self.assertIn("CTS003", ids(tail(9, *[11] * 9)))

    def test_cts003_quiet(self):
        self.assertNotIn("CTS003", ids(tail(9, *[11] * 8)))
        self.assertNotIn("CTS003", ids(tail(9, *[11] * 9), run_length=10))

    def test_cts003_run_starts_in_baseline(self):
        base = [(9, N)] * 8 + [(12, N)] * 4  # u0 still 0.001; last 4 baseline periods above center
        rows = base + [(11, N)] * 5
        self.assertIn("CTS003", ids(rows))
        self.assertNotIn("CTS003", ids(base + [(11, N)] * 4))

    def test_cts004_fires(self):
        self.assertIn("CTS004", ids(tail(13, 7, 8, 9, 10, 11, 12)))

    def test_cts004_quiet(self):
        self.assertNotIn("CTS004", ids(tail(13, 7, 8, 9, 9, 11, 12)))
        self.assertNotIn("CTS004", ids(tail(8, 9, 10, 11, 12)))  # only 5 rising periods after a 10

    def test_cts005_fires(self):
        self.assertIn("CTS005", ids(tail(9, 17, 10, 17)))

    def test_cts005_quiet(self):
        self.assertNotIn("CTS005", ids(tail(9, 17, 10, 10)))

    def test_cts006_small_expected(self):
        got = ids(BASE + [(5, 500)])  # e = 0.5
        self.assertIn("CTS006", got)
        self.assertIn("CTS001", got)  # CTS001 still runs
        for rid in ("CTS002", "CTS003", "CTS004", "CTS005"):
            self.assertNotIn(rid, got)

    def test_cts007_zero_baseline(self):
        self.assertEqual(ids([(0, N)] * 12 + [(50, N)]), ["CTS007"])

    def test_cts007_short_baseline(self):
        got = ids(tail(9, 21), baseline=(idx("2025-08"), idx("2025-12")))
        self.assertIn("CTS007", got)
        self.assertIn("CTS002", got)  # rules still run when c_B > 0

    def test_cts008_scan_inside_baseline(self):
        self.assertIn("CTS008", ids(BASE))
        self.assertNotIn("CTS008", ids(tail(10)))

    def test_signals_sorted_and_values(self):
        rows = series(tail(9, 17, 10, 21))
        sig = evaluate("FAM-T", rows, B, rows[-1].index)
        self.assertEqual([s.id for s in sig], sorted(s.id for s in sig))
        first = sig[0]
        self.assertEqual(first.id, "CTS001")
        self.assertEqual(first.values["complaints"], 21)
        self.assertAlmostEqual(first.values["expected"], 10.0)
        self.assertIn("21 complaints, expected 10.00, p=", first.message)


if __name__ == "__main__":
    unittest.main()
