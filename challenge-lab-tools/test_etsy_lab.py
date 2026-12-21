"""Run with python3 -m unittest discover -s challenge-lab-tools -v."""

import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from etsy_lab import budget_report, money, prepare_csv, validate_snapshot


def example():
    return {
        "schemaVersion": 1,
        "shopName": "Example Shop (fictional data)",
        "observedAtLabel": "2026-12-21 11:00 PK (fictional)",
        "statsPeriod": "2026-12-01 through 2026-12-21 (fictional)",
        "sourceNote": "Made-up test values; not verified seller data",
        "challenge": {"authorizedCapUSD": 20},
        "finances": {
            "postedFeesUSD": 1.8,
            "postedMarketingUSD": 0,
            "knownChatGPTFeesUSD": 0.4,
            "unassignedFeesUSD": 1.4
        }
    }


class BudgetTests(unittest.TestCase):
    def test_existing_fees_count_once(self):
        out = budget_report(example(), new_listings=3, ads="2.00")
        self.assertEqual(out["alreadyPostedTotalUSD"], "1.8")
        self.assertEqual(out["plannedAdditionalUSD"], "2.60")
        self.assertEqual(out["remainingAfterPlanUSD"], "15.60")
        self.assertFalse(out["overCap"])

    def test_shared_marketing_is_not_ignored(self):
        ex = example()
        ex["finances"]["postedMarketingUSD"] = 3.25
        self.assertEqual(budget_report(ex)["remainingAfterPlanUSD"], "14.95")

    def test_over_cap_detected(self):
        self.assertTrue(budget_report(example(), new_listings=95)["overCap"])

    def test_rejects_double_counting(self):
        ex = example()
        ex["finances"]["unassignedFeesUSD"] = 2.0
        with self.assertRaisesRegex(ValueError, "reconcile"):
            validate_snapshot(ex)

    def test_rejects_cap_raise(self):
        ex = example()
        ex["challenge"]["authorizedCapUSD"] = 50
        with self.assertRaisesRegex(ValueError, "strict"):
            validate_snapshot(ex)

    def test_rejects_nan_negative_and_fractional_cent(self):
        for value in ("NaN", "-0.02", "0.001", None, True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    money(value, "test")

    def test_requires_snapshot_provenance(self):
        ex = example()
        ex["observedAtLabel"] = ""
        with self.assertRaisesRegex(ValueError, "observedAtLabel"):
            validate_snapshot(ex)


class CsvTests(unittest.TestCase):
    def test_quoted_multiline_and_formula_injection(self):
        with TemporaryDirectory() as d:
            source = Path(d) / "source.csv"
            target = Path(d) / "out.csv"
            source.write_text('title,price\n"Weekly, \"\"Good\"\" planner",4.50\n"=HYPERLINK(1)",9.99\n"A\nB",oops\n', encoding="utf-8")
            self.assertEqual(prepare_csv(source, target)["exported"], 3)
            with target.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(rows[0]["title"], 'Weekly, "Good" planner')
            self.assertEqual(rows[1]["title"], "'=HYPERLINK(1)")
            self.assertEqual(rows[2]["price"], "")

    def test_source_not_overwritten(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "source.csv"
            path.write_text("title,price\nA,2\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "different"):
                prepare_csv(path, path)
            self.assertEqual(path.read_text(), "title,price\nA,2\n")

    def test_required_column(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "in.csv"; q = Path(d) / "out.csv"
            p.write_text("name,price\nItem,3\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "title"):
                prepare_csv(p, q)
            self.assertFalse(q.exists())

    def test_bom_alias_and_row_limit(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "in.csv"; q = Path(d) / "out.csv"
            p.write_text("\ufefflisting_title,listing_price\nA,3.50\nB,4.00\n", encoding="utf-8")
            out = prepare_csv(p, q, max_rows=1)
            self.assertEqual(out["exported"], 1)
            with q.open(encoding="utf-8", newline="") as stream:
                self.assertEqual(len(list(csv.DictReader(stream))), 1)


if __name__ == "__main__":
    unittest.main()
