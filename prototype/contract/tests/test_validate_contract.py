import copy
import json
import sys
import unittest
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import validate_contract as vc


class ContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads(vc.SCHEMA_PATH.read_text(encoding="utf-8"))
        cls.original = yaml.safe_load(
            vc.DEFAULT_CONTRACT.read_text(encoding="utf-8")
        )

    def setUp(self):
        self.contract = copy.deepcopy(self.original)

    def field(self, table, name):
        table = next(t for t in self.contract["schema"] if t["name"] == table)
        return next(f for f in table["properties"] if f["name"] == name)

    def assert_error(self, text):
        errors = vc.validate(self.contract, self.schema)
        self.assertTrue(any(text in e for e in errors), errors)

    def test_customer_contract_is_valid(self):
        self.assertEqual(vc.validate(self.contract, self.schema), [])

    def test_draft_with_unnamed_owner_cannot_be_certified(self):
        self.assertEqual(len(vc.certification_blockers(self.contract)), 2)

    def test_breaking_the_odcs_schema(self):
        del self.contract["id"]
        self.assert_error("ODCS schema")

    def test_missing_owner(self):
        self.contract["team"]["members"][0]["role"] = "steward"
        self.assert_error("role 'owner'")

    def test_missing_freshness(self):
        del self.contract["slaProperties"]
        self.assert_error("freshness")

    def test_field_without_definition(self):
        del self.field("client_360", "deposit_total")["description"]
        self.assert_error("client_360.deposit_total: no description")

    def test_field_without_classification(self):
        del self.field("golden_client", "tax_id")["classification"]
        self.assert_error("golden_client.tax_id: no valid sensitivity")

    def test_threshold_in_the_contract(self):
        rule = self.field("client_360", "exposure_total")["quality"][0]
        rule["description"] = "Exact to the cent"
        self.assert_error("belong in the workflow")

    def test_duplicate_rule_id(self):
        rule = self.field("golden_client", "country")["quality"][0]
        rule["id"] = rule["implementation"] = "CUS-REC-01"
        self.assert_error("used twice")

    def test_classification_differs_from_the_register(self):
        self.field("golden_client", "tax_id")["classification"] = "INTERNAL"
        self.assert_error("the register classifies CDE-004 CONFIDENTIAL-COMM")

    def test_critical_element_dropped(self):
        del self.field("golden_client", "lei")["customProperties"]
        self.assert_error("CDE-002 is neither")


if __name__ == "__main__":
    unittest.main()
