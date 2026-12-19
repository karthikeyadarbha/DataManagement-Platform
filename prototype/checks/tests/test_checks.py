"""Each check must pass clean data and fail when a fault is planted."""

import copy
import sys
import unittest
from pathlib import Path

CHECKS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CHECKS_DIR))

import run_checks  # also puts model, workflow and spike on the path
import review_items
from checks import CHECKS, fingerprint

WORDING = {i["id"].split(":", 1)[1]: i["statement"]
           for i in review_items.load() if i["kind"] == "quality rule"}


def clean():
    """A small load with nothing wrong: one lending record lacks a Tax ID."""
    link = lambda source, record, golden, reason: {
        "source": source, "record_id": record, "golden_id": golden,
        "match_reason": reason}
    return {
        "sources": {
            "reference": [{"reference_id": "R1"}],
            "lending": [
                {"lending_id": "L1", "currency": "USD", "exposure_amount": "9700"},
                {"lending_id": "L2", "currency": "USD", "exposure_amount": "300"}],
            "deposits": [{"account_id": "D1"}],
            "trade": [],
        },
        "crosswalk": [
            link("reference", "R1", "G1", "exact_tax_id"),
            link("lending", "L1", "G1", "exact_tax_id"),
            link("lending", "L2", None, "blank_tax_id"),
            link("deposits", "D1", "G1", "exact_tax_id"),
        ],
        "tables": {
            "golden_client": ["country", "industry_code"],
            "client_360": ["exposure_total", "exposure_as_of_date"],
            "match_decision": ["decided_by", "decided_at", "rule_used", "reason"],
        },
        "golden": [{"country": "GB", "industry_code": "6201"}],
        "client_360": [{"currency": "USD", "exposure_total": 9700,
                        "exposure_as_of_date": "2026-12-18"}],
        "matches": [{"decided_by": "a", "decided_at": "b", "rule_used": "c",
                     "reason": "d"}],
        "contract": {"schema": [{"name": "t", "properties": [
            {"name": "f", "classification": "INTERNAL"}]}]},
        "model": {"entities": [{"name": "t", "attributes": [{"name": "f"}]}]},
        "terms": [{"status": "approved", "fields": ["t.f"]}],
    }


def outcome(rule_id, inputs):
    return CHECKS[rule_id][0](inputs)


class CheckTest(unittest.TestCase):
    def expect(self, rule_id, expected, **changes):
        inputs = copy.deepcopy(clean())
        inputs.update(changes)
        found, detail = outcome(rule_id, inputs)
        self.assertEqual(found, expected, f"{rule_id}: {detail}")
        return detail

    def test_clean_data(self):
        for rule_id in ("B239-03", "B239-05", "B239-09", "B239-13", "B239-14",
                        "B239-18"):
            self.expect(rule_id, "pass")

    def test_field_without_an_approved_term(self):
        self.expect("B239-03", "fail", terms=[{"status": "proposed", "fields": ["t.f"]}])
        self.expect("B239-03", "fail", terms=[])

    def test_unexplained_difference(self):
        short = [{"currency": "USD", "exposure_total": 9600,
                  "exposure_as_of_date": "x"}]
        self.assertIn("unexplained 1.00", self.expect("B239-05", "fail", client_360=short))

    def test_unmatched_record_with_no_reason(self):
        crosswalk = clean()["crosswalk"]
        crosswalk[2]["match_reason"] = ""
        for rule_id in ("B239-05", "B239-09"):
            self.expect(rule_id, "fail", crosswalk=crosswalk)

    def test_record_dropped_from_the_load(self):
        crosswalk = [r for r in clean()["crosswalk"] if r["record_id"] != "L2"]
        for rule_id in ("B239-05", "B239-09"):
            self.expect(rule_id, "fail", crosswalk=crosswalk)

    def test_wrong_or_missing_source_files_are_not_judged(self):
        other = clean()["sources"]
        other["lending"] = other["lending"][:1]
        for sources in (None, other):
            for rule_id in ("B239-05", "B239-09"):
                self.expect(rule_id, "not run", sources=sources)

    def test_as_of_date_never_passes_while_lateness_is_unknown(self):
        self.expect("B239-12", "not run")
        self.expect("B239-12", "fail", tables={"client_360": ["exposure_total"]})

    def test_missing_industry(self):
        self.expect("B239-13", "fail", golden=[{"country": "GB", "industry_code": ""}])
        self.expect("B239-13", "fail", tables={"golden_client": ["country"]})

    def test_manual_matches(self):
        self.expect("B239-14", "fail", matches=[
            {"decided_by": "a", "decided_at": "b", "rule_used": "c", "reason": ""}])
        self.expect("B239-14", "not run", tables={})

    def test_unclassified_field(self):
        self.expect("B239-18", "fail", contract={"schema": []})

    def test_masking_is_never_passed(self):
        self.expect("B239-21", "not run")


class ApprovalTest(unittest.TestCase):
    def items(self, **approved):
        return {f"rule:{rule_id.replace('_', '-')}": {"approved": wording}
                for rule_id, wording in approved.items()}

    def test_checks_match_the_wording_in_the_rules_file(self):
        for rule_id, (_, written_for, _, _) in CHECKS.items():
            self.assertEqual(written_for, fingerprint(WORDING[rule_id]),
                             f"{rule_id} was reworded: review its check")

    def test_only_approved_rules_run(self):
        self.assertEqual(run_checks.plan({}, trial=False), [])
        steps = run_checks.plan(self.items(B239_05=WORDING["B239-05"]), trial=False)
        self.assertEqual([(s[0], s[2]) for s in steps], [("B239-05", True)])

    def test_trial_runs_the_rest_without_counting_them(self):
        steps = run_checks.plan(self.items(B239_05=WORDING["B239-05"]), trial=True)
        self.assertEqual(len(steps), len(CHECKS))
        self.assertEqual([s[0] for s in steps if s[2]], ["B239-05"])

    def test_corrected_wording_stops_the_check(self):
        steps = run_checks.plan(self.items(B239_05="Another wording."), trial=False)
        result, = run_checks.run(steps, clean())
        self.assertEqual((result["outcome"], result["counts"]), ("not run", False))


if __name__ == "__main__":
    unittest.main()
