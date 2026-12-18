import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import model_tool as mt


def matching_contract(model):
    """A contract that agrees exactly with the model."""
    tables = []
    for entity in model["entities"]:
        if entity["in_contract"] != "yes":
            continue
        fields = []
        for attribute in entity["attributes"]:
            field = {"name": attribute["name"]}
            if attribute["name"] in entity["key"]:
                field["primaryKey"] = True
                field["primaryKeyPosition"] = (
                    entity["key"].index(attribute["name"]) + 1
                )
            if "cde" in attribute:
                field["customProperties"] = [
                    {"property": "cdeId", "value": attribute["cde"]}
                ]
            fields.append(field)
        tables.append({"name": entity["name"], "properties": fields})
    return {"schema": tables}


class ModelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = mt._load(mt.MODEL_PATH)

    def setUp(self):
        self.model = copy.deepcopy(self.original)
        self.contract = matching_contract(self.model)

    def entity(self, name):
        return next(e for e in self.model["entities"] if e["name"] == name)

    def table(self, name):
        return next(t for t in self.contract["schema"] if t["name"] == name)

    def differences(self):
        return mt.contract_differences(self.model, self.contract)

    def test_model_file_is_sound(self):
        self.assertEqual(mt.model_errors(self.model), [])

    def test_generated_page_is_current(self):
        self.assertEqual(
            mt.OUTPUT_PATH.read_text(encoding="utf-8"), mt.render(self.model)
        )

    def test_key_must_be_an_attribute(self):
        self.entity("golden_client")["key"] = ["nothing"]
        self.assertIn("nothing", " ".join(mt.model_errors(self.model)))

    def test_relationship_to_unknown_entity(self):
        self.model["relationships"][0]["to"] = "nobody"
        self.assertIn("nobody", " ".join(mt.model_errors(self.model)))

    def test_matching_contract_has_no_differences(self):
        self.assertEqual(self.differences(), [])

    def test_missing_and_extra_fields(self):
        self.table("golden_client")["properties"][-1]["name"] = "loaded_at"
        self.assertEqual(
            self.differences(),
            [
                "golden_client.load_time: missing from the contract",
                "golden_client.loaded_at: not in the model",
            ],
        )

    def test_different_key(self):
        del self.table("client_360")["properties"][0]["primaryKey"]
        self.assertIn("client_360: key is", self.differences()[0])

    def test_missing_table(self):
        self.contract["schema"].remove(self.table("match_decision"))
        self.assertEqual(
            self.differences(), ["match_decision: missing from the contract"]
        )

    def test_internal_entity_in_contract(self):
        self.entity("golden_client")["in_contract"] = "no"
        self.assertIn("internal in the model", self.differences()[0])


if __name__ == "__main__":
    unittest.main()
