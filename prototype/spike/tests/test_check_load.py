import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import check_load


def cross(source, record_id, golden_id, reason="exact_tax_id"):
    return {
        "source": source,
        "record_id": record_id,
        "golden_id": golden_id,
        "match_reason": reason,
    }


def record(source, record_id):
    return {"source": source, "record_id": record_id}


class CheckTest(unittest.TestCase):
    def test_blank_tax(self):
        manifest = {
            "planted": {
                "blank_tax_ids": [record("lending", "L-1"), record("lending", "L-2")]
            }
        }
        rows = [
            cross("lending", "L-1", None, "blank_tax_id"),
            cross("lending", "L-2", None, "blank_tax_id"),
        ]
        self.assertTrue(check_load.check_blank_tax(manifest, rows)["passed"])
        self.assertFalse(check_load.check_blank_tax(manifest, rows[:1])["passed"])

    def test_duplicates_need_ninety_percent(self):
        manifest = {
            "true_clients": [
                {"true_client_id": f"C-{i}", "tax_id": f"T{i}"} for i in range(10)
            ],
            "planted": {
                "duplicate_names": [
                    {"true_client_id": f"C-{i}", **record("deposits", f"A-{i}")}
                    for i in range(10)
                ]
            },
        }
        golden = [{"golden_id": f"G-{i}", "tax_id": f"T{i}"} for i in range(10)]

        def run(linked):
            rows = [
                cross("deposits", f"A-{i}", f"G-{i}" if i < linked else None)
                for i in range(10)
            ]
            return check_load.check_duplicates(manifest, rows, golden)

        self.assertTrue(run(9)["passed"])
        self.assertFalse(run(8)["passed"])

    def test_false_merges(self):
        def client(client_id, record_id):
            return {
                "true_client_id": client_id,
                "records": [record("reference", record_id)],
            }

        manifest = {
            "true_clients": [
                client("C-1", "R-1"),
                client("C-2", "R-2"),
                client("C-3", "R-3"),
            ],
            "planted": {"false_merge_trap": {"true_client_ids": ["C-1", "C-2"]}},
        }

        def run(*golden_ids):
            rows = [
                cross("reference", f"R-{i}", golden_id)
                for i, golden_id in enumerate(golden_ids, 1)
            ]
            return check_load.check_false_merges(manifest, rows)

        self.assertTrue(run("G-1", "G-2", "G-3")["passed"])
        merged = run("G-1", "G-2", "G-2")  # not the trap pair
        self.assertFalse(merged["passed"])
        self.assertIn("trap clients kept apart", merged["detail"])
        trapped = run("G-1", "G-1", "G-3")
        self.assertFalse(trapped["passed"])
        self.assertIn("NOT kept apart", trapped["detail"])

    def test_personal_loans(self):
        manifest = {
            "planted": {
                "personal_loans": [
                    record("lending", "L-1"),
                    record("lending", "L-2"),
                ]
            }
        }
        linked = [cross("lending", "L-1", "G-1"), cross("lending", "L-2", "G-2")]
        self.assertTrue(check_load.check_personal(manifest, linked)["passed"])
        unlinked = [linked[0], cross("lending", "L-2", None)]
        self.assertFalse(check_load.check_personal(manifest, unlinked)["passed"])

    def test_reconciliation(self):
        lending = [
            {"lending_id": "L-1", "currency": "GBP", "exposure_amount": 1000},
            {"lending_id": "L-2", "currency": "GBP", "exposure_amount": 250},
            {"lending_id": "L-3", "currency": "USD", "exposure_amount": 500},
        ]
        crosswalk = [
            cross("lending", "L-1", "G-1"),
            cross("lending", "L-2", None, "blank_tax_id"),
            cross("lending", "L-3", "G-1"),
        ]

        def run(gbp_total):
            client_rows = [
                {"currency": "GBP", "exposure_total": gbp_total},
                {"currency": "USD", "exposure_total": 500},
            ]
            return check_load.check_reconciliation(lending, crosswalk, client_rows)

        matched = run(1000)
        self.assertTrue(matched["passed"])
        self.assertIn("unmatched GBP 2.50, USD 0.00", matched["detail"])
        one_cent_out = run(999)
        self.assertFalse(one_cent_out["passed"])
        self.assertIn("GBP off by -0.01", one_cent_out["detail"])

    def test_load_counts(self):
        reference = [{"tax_id": "1"}, {"tax_id": "2"}, {"tax_id": ""}]
        golden = [{}, {}]
        crosswalk = [{}] * 5

        def passed(golden_rows, crosswalk_rows):
            return check_load.check_load_counts(
                reference, crosswalk_rows, golden_rows, 5
            )["passed"]

        self.assertTrue(passed(golden, crosswalk))
        self.assertFalse(passed(golden[:1], crosswalk))
        self.assertFalse(passed(golden, crosswalk[:4]))

    def test_client_totals(self):
        def client(client_id, tax_id, *records):
            return {
                "true_client_id": client_id,
                "tax_id": tax_id,
                "records": [record(*r) for r in records],
            }

        manifest = {
            "true_clients": [
                client("C-1", "1", ("lending", "L-1"), ("deposits", "A-1")),
                client("C-2", "2", ("lending", "L-2"), ("lending", "L-3")),
            ]
        }

        def loan(lending_id, tax_id, amount, product="commercial"):
            return {
                "lending_id": lending_id,
                "tax_id": tax_id,
                "currency": "GBP",
                "exposure_amount": amount,
                "product_type": product,
            }

        lending = [
            loan("L-1", "1", 100),
            loan("L-2", "2", 200, "personal"),
            loan("L-3", "", 999),  # unmatched, so in no client's total
        ]
        deposits = [
            {"account_id": "A-1", "tax_id": "1", "currency": "GBP",
             "balance_amount": 50}
        ]
        golden = [{"golden_id": "G-1", "tax_id": "1"},
                  {"golden_id": "G-2", "tax_id": "2"}]

        def run(first, second):
            client_rows = [
                {"golden_id": golden_id, "currency": "GBP",
                 "exposure_total": exposure, "deposit_total": deposit,
                 "personal_loan_count": loans}
                for golden_id, (exposure, deposit, loans)
                in (("G-1", first), ("G-2", second))
            ]
            return check_load.check_client_totals(
                manifest, lending, deposits, golden, client_rows
            )

        self.assertTrue(run((100, 50, 0), (200, 0, 1))["passed"])
        self.assertFalse(run((100, 0, 0), (200, 0, 1))["passed"])  # deposit lost
        self.assertFalse(run((100, 50, 0), (200, 0, 0))["passed"])  # loan count
        moved = run((300, 50, 0), (0, 0, 1))  # sum per currency still right
        self.assertFalse(moved["passed"])
        self.assertIn("2 of 2 rows differ", moved["detail"])

    def test_exit_code_and_overall_line(self):
        good = {"name": "a", "passed": True, "detail": ""}
        bad = {"name": "b", "passed": False, "detail": ""}
        for results, code, word in (([good], 0, "PASS"), ([good, bad], 1, "FAIL")):
            self.assertEqual(check_load.exit_code(results), code)
            overall = check_load.format_report(results).splitlines()[-1]
            self.assertEqual(overall.split(), ["Overall", word, "exit", str(code)])


if __name__ == "__main__":
    unittest.main()
