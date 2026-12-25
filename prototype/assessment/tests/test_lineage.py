"""The declared flows match what the loader does, and the lineage view says so."""

import copy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ASSESSMENT = Path(__file__).resolve().parents[1]
PROTOTYPE = ASSESSMENT.parent
for folder in (ASSESSMENT, PROTOTYPE / "model", PROTOTYPE / "spike"):
    sys.path.insert(0, str(folder))

import lineage
import load_exact
import scan_sources as scanner

REGISTER = ASSESSMENT / "sources.yaml"
CONTRACT = PROTOTYPE / "contract" / "customer.odcs.yaml"
GENERATOR = PROTOTYPE / "spike" / "generate_sources.py"
SOURCES = ("reference", "lending", "deposits", "trade")


def publish(data):
    golden, by_tax = load_exact.build_golden(data["reference"])
    crosswalk = load_exact.build_crosswalk(*(data[s] for s in SOURCES), by_tax)
    totals = load_exact.build_client_360(data["lending"], data["deposits"], crosswalk)
    return {"golden_client": golden, "client_crosswalk": crosswalk,
            "client_360": totals}


class RegisterTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.systems, cls.feeds, cls.fields = lineage.read(REGISTER, CONTRACT)
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run([sys.executable, str(GENERATOR), "--out", folder],
                           check=True, capture_output=True)
            cls.data = {s: load_exact.read_rows(Path(folder) / f"{s}.csv")
                        for s in SOURCES}
            cls.scan = scanner.scan(scanner.read_register(), folder)

    def test_the_declared_columns_are_the_ones_the_loader_uses(self):
        before = publish(self.data)
        used = {}
        for source in SOURCES:
            for column in self.data[source][0]:
                changed = copy.deepcopy(self.data)
                for row in changed[source]:
                    row[column] = row[column][::-1]
                after = publish(changed)
                tables = {t for t in before if before[t] != after[t]}
                if tables:
                    used[(source, column)] = tables
        declared = {}
        for feed in self.feeds:
            for column in feed["columns"]:
                declared.setdefault((feed["from"], column["column"]), set()).add(
                    column["into"].split(".")[0])
        self.assertEqual(set(declared), set(used))
        for key, tables in declared.items():
            self.assertLessEqual(tables, used[key], key)

    def view(self, mappings=None, terms=(), scan=None):
        return lineage.build(self.systems, self.feeds, self.fields,
                             self.scan if scan is None else scan,
                             mappings or {}, list(terms))

    def field(self, view, name):
        return next(f for f in view["fields"] if f["field"] == name)

    def test_shows_fields_with_no_feed_and_columns_that_feed_nothing(self):
        view = self.view()
        self.assertEqual(self.field(view, "client_360.exposure_as_of_date")["sources"], [])
        self.assertEqual(self.field(view, "golden_client.surviving_golden_id")["sources"], [])
        self.assertEqual(len(self.field(view, "golden_client.lei")["sources"]), 1)
        dropped = {(c["system"], c["column"]) for c in view["not_carried"]}
        self.assertIn(("Lending system", "country"), dropped)
        self.assertNotIn(("Client reference extract", "lei"), dropped)
        self.assertIn(("Trade system", "counterparty_name"), dropped)

    def test_joins_the_business_term_and_the_mapping(self):
        term = {"id": "legal-name", "cde": "CDE-003",
                "fields": ["golden_client.legal_name"]}
        mapping = {"element": "CDE-002", "approved_element": None, "state": "drafted"}
        found = self.field(self.view({("reference", "legal_name"): mapping}, [term]),
                           "golden_client.legal_name")
        self.assertEqual([t["id"] for t in found["terms"]], ["legal-name"])
        source = found["sources"][0]
        self.assertEqual(source["mapping"], {"element": "CDE-002", "state": "drafted"})
        self.assertIn("CDE-003", source["conflict"])
        mapping["approved_element"] = "CDE-003"
        found = self.field(self.view({("reference", "legal_name"): mapping}, [term]),
                           "golden_client.legal_name")
        self.assertIsNone(found["sources"][0]["conflict"])

    def test_marks_a_declared_column_the_scan_did_not_see(self):
        scan = copy.deepcopy(self.scan)
        lending = next(s for s in scan if s["source_id"] == "lending")
        lending["columns"] = [c for c in lending["columns"]
                              if c["name"] != "exposure_amount"]
        source = self.field(self.view(scan=scan), "client_360.exposure_total")["sources"][0]
        self.assertFalse(source["in_scan"])
        never = self.field(self.view(scan=[]), "client_360.exposure_total")["sources"][0]
        self.assertIsNone(never["in_scan"])

    def test_only_the_contracts_system_feeds_a_published_field(self):
        found = lineage.flow(
            "lending", "trade", {"lending": "Lending system", "trade": "Trade system"},
            "file", "daily", [{"column": "exposure_amount", "use": "copied",
                               "into": "client_360.exposure_total"}])
        item = {"id": "flow:lending.trade", "state": "submitted", "approved_flow": None,
                "flow": {**found, "basis": "Added in the portal."}}
        view = lineage.build(self.systems, self.feeds, self.fields, [], {}, [], [item])
        self.assertIn("lending", [f["from"] for f in view["flows"]
                                  if f["to"] == "trade"])
        sources = self.field(view, "client_360.exposure_total")["sources"]
        self.assertEqual(len(sources), 1)  # the register's flow into Client 360 only
        lineage.check_columns(
            [{"column": "a", "use": "copied", "into": "positions.amount"}], None)
        with self.assertRaises(ValueError):
            lineage.check_columns(
                [{"column": "a", "use": "copied", "into": "two words"}], None)

    def test_each_flow_is_owned_by_the_sending_system(self):
        drafts = {d["id"]: d for d in lineage.drafts(self.systems, self.feeds)}
        lending = drafts["flow:lending.client360"]
        self.assertEqual(lending["owner"], "Head of Commercial Lending")
        # approval covers every line, so every line is in the wording
        for line in lending["flow"]["columns"]:
            self.assertIn(f"{line['column']} into {line['into']}: {line['use']}",
                          lending["statement"])

    def test_refuses_a_register_that_claims_too_much(self):
        register = yaml.safe_load(REGISTER.read_text(encoding="utf-8"))
        for change in ({"evidence": "confirmed"}, {"from": "nowhere"}, {"basis": ""},
                       {"columns": [{"column": "a", "use": "copied", "into": "x.y"}]}):
            broken = copy.deepcopy(register)
            broken["feeds"][0].update(change)
            with tempfile.TemporaryDirectory() as folder, self.subTest(change):
                path = Path(folder) / "sources.yaml"
                path.write_text(yaml.safe_dump(broken), encoding="utf-8")
                with self.assertRaises(ValueError):
                    lineage.read(path, CONTRACT)


if __name__ == "__main__":
    unittest.main()
