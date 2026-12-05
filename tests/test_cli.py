import json
import os
import tempfile
import unittest
import xml.etree.ElementTree as ET

from tests.helpers import SAMPLES, run_cli

COUNTS = SAMPLES / "counts.csv"
BASE = "2025-01:2025-12"


class CliTest(unittest.TestCase):
    def test_quarterly_exit_0(self):
        code, out, _ = run_cli("scan", SAMPLES / "quarterly.csv", "--baseline", "2024-Q1:2025-Q2")
        self.assertEqual(code, 0)
        self.assertIn("signals: 0 alert, 0 watch, 0 info", out)

    def test_counts_exit_1(self):
        code, out, _ = run_cli("scan", COUNTS, "--baseline", BASE)
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("period 2026-10, baseline 2025-01:2025-12, 5 families\n"))

    def test_bad_gap_exit_2(self):
        code, out, err = run_cli("scan", SAMPLES / "bad_gap.csv", "--baseline", BASE)
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertRegex(err, r"^CTS090 line \d+: family FAM-A has no row for 2025-04")

    def test_json_sorted_and_counts(self):
        code, out, _ = run_cli("scan", COUNTS, "--baseline", BASE, "--format", "json")
        self.assertEqual(code, 1)
        doc = json.loads(out)
        self.assertEqual(out, json.dumps(doc, sort_keys=True, indent=2) + "\n")
        self.assertEqual(list(doc), sorted(doc))
        for level in ("alert", "watch", "info"):
            self.assertEqual(doc["counts"][level], sum(1 for s in doc["signals"] if s["severity"] == level))
        self.assertEqual(doc["counts"], {"alert": 2, "info": 1, "watch": 2})
        self.assertEqual(doc["period"], "2026-10")

    def test_family_filter(self):
        code, out, _ = run_cli("scan", COUNTS, "--baseline", BASE, "--family", "FAM-C", "--format", "csv")
        self.assertEqual(code, 0)
        lines = out.strip().splitlines()
        self.assertEqual(lines[0], "id,severity,family,period,message")
        self.assertEqual([ln.split(",")[:3] for ln in lines[1:]], [["CTS003", "watch", "FAM-C"]])
        code, _, err = run_cli("scan", COUNTS, "--baseline", BASE, "--family", "FAM-Z")
        self.assertEqual(code, 2)
        self.assertIn("CTS090", err)

    def test_svg_parses(self):
        fd, path = tempfile.mkstemp(suffix=".svg")
        os.close(fd)
        try:
            code, out, _ = run_cli("chart", COUNTS, "--family", "FAM-B", "--baseline", BASE,
                                   "--format", "svg", "--out", path)
            self.assertEqual((code, out), (0, ""))
            root = ET.parse(path).getroot()
        finally:
            os.remove(path)
        self.assertTrue(root.tag.endswith("svg"))
        self.assertEqual(len(root.findall("{http://www.w3.org/2000/svg}circle")), 22)

    def test_chart_text_rows(self):
        code, out, _ = run_cli("chart", COUNTS, "--family", "FAM-B", "--baseline", BASE)
        self.assertEqual(code, 0)
        lines = out.splitlines()
        self.assertEqual(len(lines), 2 + 22)
        self.assertTrue(lines[-1].startswith("2026-10"))
        self.assertTrue(lines[-1].endswith("CTS001 CTS002"))

    def test_rules_table(self):
        code, out, _ = run_cli("rules")
        self.assertEqual(code, 0)
        for n in range(1, 9):
            self.assertIn(f"CTS00{n}", out)

    def test_usage_error_exit_2(self):
        code, _, err = run_cli("scan", COUNTS)
        self.assertEqual(code, 2)
        self.assertIn("CTS090 usage", err)
        code, _, _ = run_cli("scan", COUNTS, "--baseline", BASE, "--run-length", "13")
        self.assertEqual(code, 2)
        code, _, _ = run_cli("scan", COUNTS, "--baseline", "2025-Q1:2025-Q4")
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
