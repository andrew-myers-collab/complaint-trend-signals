import unittest

from cts.data import DataError, format_period, parse_period, parse_range, read_counts
from tests.helpers import SAMPLES, TempCsv, run_cli

HEAD = "period,family,complaints,units\n"


class DataChecksTest(unittest.TestCase):
    def assertBad(self, text, needle, line=None):
        with TempCsv(text) as path:
            with self.assertRaises(DataError) as ctx:
                read_counts(path)
        self.assertIn(needle, str(ctx.exception))
        if line is not None:
            self.assertTrue(str(ctx.exception).startswith(f"line {line}:"), str(ctx.exception))

    def test_missing_column(self):
        self.assertBad("period,family,complaints\n2025-01,FAM-A,3\n", "missing column units", 1)

    def test_bad_period_format(self):
        self.assertBad(HEAD + "2025-13,FAM-A,3,100\n", "bad period", 2)

    def test_mixed_period_kinds(self):
        self.assertBad(HEAD + "2025-01,FAM-A,3,100\n2025-Q1,FAM-B,3,100\n", "mixes", 3)

    def test_negative_or_non_integer_count(self):
        self.assertBad(HEAD + "2025-01,FAM-A,-1,100\n", "negative", 2)
        self.assertBad(HEAD + "2025-01,FAM-A,2.5,100\n", "not an integer", 2)

    def test_units_not_positive(self):
        self.assertBad(HEAD + "2025-01,FAM-A,1,0\n", "must be > 0", 2)

    def test_duplicate_period_family(self):
        self.assertBad(HEAD + "2025-01,FAM-A,1,100\n2025-01,FAM-A,2,100\n", "duplicate", 3)

    def test_period_gap(self):
        self.assertBad(HEAD + "2025-01,FAM-A,1,100\n2025-03,FAM-A,1,100\n", "no row for 2025-02", 3)

    def test_baseline_with_no_rows(self):
        with TempCsv(HEAD + "2025-01,FAM-A,1,100\n2025-02,FAM-A,1,100\n") as path:
            code, _, err = run_cli("scan", path, "--baseline", "2020-01:2020-12")
        self.assertEqual(code, 2)
        self.assertIn("CTS090 baseline 2020-01:2020-12 has no rows", err)

    def test_alpha_out_of_range(self):
        for alpha in ("0", "0.5", "0.7", "-0.1"):
            code, _, err = run_cli("scan", SAMPLES / "counts.csv", "--baseline", "2025-01:2025-12", "--alpha", alpha)
            self.assertEqual(code, 2, alpha)
            self.assertIn("CTS090", err)

    def test_extra_columns_ignored(self):
        with TempCsv("note,period,family,units,complaints\nx,2025-01,FAM-A,100,1\n") as path:
            kind, fams = read_counts(path)
        self.assertEqual((kind, fams["FAM-A"][0].complaints, fams["FAM-A"][0].units), ("M", 1, 100))


class PeriodParseTest(unittest.TestCase):
    def test_quarterly_parse_and_order(self):
        self.assertEqual(parse_period("2025-Q4")[0], "Q")
        self.assertLess(parse_period("2025-Q4")[1], parse_period("2026-Q1")[1])
        self.assertEqual(parse_period("2026-Q1")[1] - parse_period("2025-Q4")[1], 1)
        self.assertEqual(format_period("Q", parse_period("2024-Q3")[1]), "2024-Q3")

    def test_monthly_parse_and_order(self):
        self.assertEqual(parse_period("2026-01")[1] - parse_period("2025-12")[1], 1)
        self.assertEqual(format_period("M", parse_period("2025-07")[1]), "2025-07")
        for bad in ("2025-1", "2025-Q5", "25-01", "2025-00", "2025/01"):
            with self.assertRaises(ValueError):
                parse_period(bad)

    def test_range_kind_must_match(self):
        with self.assertRaises(DataError):
            parse_range("2025-Q1:2025-Q4", "M")
        with self.assertRaises(DataError):
            parse_range("2025-06:2025-01", "M")
        self.assertEqual(parse_range("2025-Q1:2025-Q4", "Q"), (parse_period("2025-Q1")[1], parse_period("2025-Q4")[1]))


if __name__ == "__main__":
    unittest.main()
