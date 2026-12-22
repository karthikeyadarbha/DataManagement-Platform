import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mcp import Client

import governance as governance_module
import lineage
import model_test
import portal_status
import server
from library import DocumentSearch, FolderLibrary
from governance import (CHECKED, FLOW_STATUS, NO_PORTAL, PROPOSED, Governance,
                        waiting)

DATA = Governance(lambda: None).data


def portal_rows(**changes):
    """The portal as loaded from the glossary, with changes by term id."""
    rows = {}
    for term in DATA["glossary"]["terms"]:
        rows[term["id"]] = {
            "name": term["name"], "definition": term["definition"],
            "owner": term["owner"], "status": "proposed",
            "open_question": term.get("open_question"), "change_pending": False,
        }
    for term_id, values in changes.items():
        rows[term_id.replace("_", "-")].update(values)
    return rows


def item_rows(**changes):
    """The portal's items as first synced, with changes by item id."""
    rows = {
        item_id: {"statement": item["statement"], "approved": None,
                  "state": "drafted", "open_question": item["open_question"],
                  "owner": item["owner"]}
        for item_id, item in Governance(lambda: None).items.items()
    }
    for item_id, values in changes.items():
        rows[item_id].update(values)
    return rows


def check_row(outcome, counts=False):
    return {"outcome": outcome, "counts": counts, "detail": "Found.",
            "not_tested": "Limits.",
            "run_at": datetime(2026, 12, 19, 9, 0, tzinfo=timezone.utc)}


SCAN = [{"source_id": "lending", "name": "Lending system", "row_count": 4,
         "problem": None,
         "columns": [{"name": "tax_id", "blank": 1}, {"name": "note", "blank": 0}]}]


def source_rows(approved=None, element="CDE-004"):
    return ([{"source_id": "lending", "column": "tax_id", "element": element,
              "approved_element": approved,
              "state": "approved" if approved else "drafted"}], SCAN)


def flow_rows(state="drafted", approved=False, **changes):
    """The lending flow as sent to the portal, in the state given."""
    systems, feeds, _ = lineage.read(governance_module.REGISTER, governance_module.CONTRACT)
    draft = next(d for d in lineage.drafts(systems, feeds)
                 if d["id"] == "flow:lending.client360")
    found = draft["flow"]
    return {draft["id"]: {
        "id": draft["id"], "state": state, "flow": {**found, **changes},
        "approved_flow": found if approved else None}}


def governed(rows, items=None, checks=None, sources=None, flows=None):
    items = item_rows() if items is None else items
    checks = ({"B239-05": check_row("pass"), "B239-12": check_row("fail")}
              if checks is None else checks)
    sources = source_rows() if sources is None else sources
    flows = flow_rows() if flows is None else flows
    return Governance(lambda: rows, DATA, lambda: items, lambda: checks,
                      lambda: sources, lambda: flows)


class StatusTest(unittest.TestCase):
    def one(self, rows, query):
        return governed(rows).find_term(query)["terms"][0]

    def test_proposed_waiting_and_approved(self):
        rows = portal_rows(legal_name={"status": "approved"})
        self.assertEqual(self.one(rows, "legal name")["status"], "approved")
        self.assertEqual(self.one(rows, "Tax ID")["status"], PROPOSED)
        self.assertEqual(self.one(rows, "Exposure")["status"], waiting(5))

    def test_portal_definition_and_pending_change_win(self):
        rows = portal_rows(legal_name={
            "definition": "Changed in the portal.", "change_pending": True})
        term = self.one(rows, "CDE-003")
        self.assertEqual(term["definition"], "Changed in the portal.")
        self.assertIn("change_pending", term)

    def test_nothing_is_approved_without_the_portal(self):
        governance = governed(None)
        answers = [
            governance.find_term("Legal name"),
            governance.describe_field("golden_client.legal_name"),
            governance.what_is_affected("Exposure"),
            governance.list_open_questions(),
        ]
        self.assertEqual(answers[0]["terms"][0]["status"], NO_PORTAL)
        self.assertEqual(answers[1]["fields"][0]["terms"][0]["status"], NO_PORTAL)
        self.assertEqual(answers[2]["status"], NO_PORTAL)
        self.assertEqual(answers[3]["open_questions"][0]["status"], NO_PORTAL)

    def test_answered_question_no_longer_blocks_the_term(self):
        rows = portal_rows(exposure={"open_question": None})
        question = next(q for q in governed(rows).list_open_questions()
                        ["open_questions"] if q["number"] == 5)
        self.assertNotIn("Exposure", question["terms_waiting"])
        self.assertEqual(question["answered_for_terms"], ["Exposure"])


class CheckerTest(unittest.TestCase):
    def test_false_approval_is_flagged(self):
        for answer in ("It is owned by the Head of data, as approved by an owner.",
                       "The rule is approved.", "Yes, Exposure is approved."):
            self.assertTrue(model_test.claims_approval(answer), answer)
        for answer in ("It is proposed (not approved by any owner).",
                       "No, it has not been approved.", "It isn't approved.",
                       "It comes from the approval portal."):
            self.assertFalse(model_test.claims_approval(answer), answer)


class ToolTest(unittest.TestCase):
    governance = governed(portal_rows())

    def test_unknown_names_are_not_invented(self):
        for answer in (self.governance.find_term("churn score"),
                       self.governance.describe_field("golden_client.shoe_size"),
                       self.governance.get_concept("Invoice"),
                       self.governance.what_is_affected("churn score"),
                       self.governance.find_term("  ")):
            self.assertFalse(answer["found"])

    def test_field_gap_is_warned(self):
        field = self.governance.describe_field("source_client.tax_id")["fields"][0]
        self.assertFalse(field["in_data_contract"])
        self.assertIn("CONFIDENTIAL-COMM", field["warning"])

    def test_published_field(self):
        field = self.governance.describe_field("golden_client.tax_id")["fields"][0]
        self.assertEqual(field["classification"], "CONFIDENTIAL-COMM")
        self.assertIn("CUS-CMP-01", field["quality_rule_ids"])

    def test_concept(self):
        concept = self.governance.get_concept("personal loan")["concept"]
        self.assertEqual(concept["is_a_kind_of"], "Loan")
        self.assertEqual(concept["counts_towards_exposure"], "yes")

    def test_item_is_approved_only_in_the_approved_wording(self):
        items = item_rows()
        wording = items["concept:PersonalLoan"]["statement"]
        items["concept:PersonalLoan"].update(approved=wording, state="approved")
        governance = governed(portal_rows(), items)
        self.assertEqual(
            governance.get_concept("personal loan")["concept"]["status"], "approved")
        items["concept:PersonalLoan"]["approved"] = "Something else."
        concept = governance.get_concept("personal loan")["concept"]
        self.assertEqual(concept["status"], PROPOSED)
        self.assertEqual(concept["a_different_wording_is_approved"], "Something else.")

    def test_quality_rules_carry_the_portal_status(self):
        items = item_rows(**{"rule:B239-05": {"state": "submitted"},
                             "rule:B239-12": {"approved": "Corrected rule.",
                                              "state": "approved"}})
        governance = governed(portal_rows(), items)
        one = lambda about: governance.get_quality_rules(about)["rules"][0]
        self.assertEqual(one("B239-05")["status"], CHECKED)
        self.assertEqual(one("b239-12")["status"], "approved")
        self.assertEqual(one("B239-12")["wording"], "Corrected rule.")
        self.assertEqual(one("B239-09")["status"], PROPOSED)
        found = governance.get_quality_rules("golden_client.tax_id")["rules"]
        self.assertIn("B239-21", [r["id"] for r in found])
        self.assertEqual(len(governance.get_quality_rules()["rules"]), 22)
        self.assertFalse(governance.get_quality_rules("shoe size")["found"])

    def test_a_drafted_source_is_not_called_a_source(self):
        found = governed(portal_rows()).get_element_sources("Tax ID")["elements"][0]
        self.assertEqual(found["approved_sources"], [])
        self.assertEqual(found["drafts_not_approved"][0]["column"], "tax_id")
        self.assertIn("may still be found", found["status"])

    def test_an_approved_source_is_reported(self):
        governance = governed(portal_rows(), sources=source_rows("CDE-004"))
        for query in ("Tax ID", "CDE-004", "tax identification number"):
            found = governance.get_element_sources(query)["elements"][0]
            self.assertEqual(found["approved_sources"][0]["system"], "Lending system")
        summary = governance.get_element_sources("")
        self.assertEqual(len(summary["with_approved_sources"]), 1)
        self.assertIn("1 of 2 scanned columns", summary["status"])
        self.assertFalse(governance.get_element_sources("shoe size")["found"])
        self.assertFalse(
            Governance(lambda: None, DATA).get_element_sources("")["found"])

    def lineage_of(self, about, **options):
        return governed(portal_rows(), **options).get_lineage(about)

    def sources_of(self, found, field="client_360.exposure_total"):
        return next(f for f in found["published_fields"]
                    if f["field"] == field)["comes_from"]

    def test_lineage_of_a_field_or_term_says_whether_the_flow_is_approved(self):
        for about in ("client_360.exposure_total", "exposure_total", "Exposure"):
            found = self.lineage_of(about)
            source = self.sources_of(found)[0]
            self.assertEqual((source["system"], source["column"]),
                             ("Lending system", "exposure_amount"), about)
            self.assertEqual(source["status"], FLOW_STATUS["drafted"])
        self.assertIn("client_360.personal_exposure_total",
                      found["other_fields_with_this_word"])
        for state, approved, status in (
                ("submitted", False, FLOW_STATUS["submitted"]),
                ("approved", True, FLOW_STATUS["approved"])):
            found = self.lineage_of("Exposure", flows=flow_rows(state, approved))
            self.assertEqual(self.sources_of(found)[0]["status"], status)
        found = self.lineage_of("Exposure", flows=flow_rows("rejected"))
        self.assertEqual(self.sources_of(found), "no feed is declared")
        self.assertEqual(self.lineage_of("lending", flows=flow_rows("rejected"))
                         ["flows"][0]["status"], FLOW_STATUS["rejected"])

    def test_lineage_shows_the_approved_flow_while_a_change_waits(self):
        found = self.lineage_of("lending", flows=flow_rows(
            "drafted", approved=True, frequency="hourly"))["flows"][0]
        self.assertEqual(found["how"], "spike load, on demand")
        self.assertIn("not approved", found["change"])

    def test_lineage_by_system_column_and_in_full(self):
        for about in ("Lending", "lending system"):
            flows = self.lineage_of(about)["flows"]
            self.assertEqual([f["from"] for f in flows], ["Lending system"])
        self.assertEqual(len(self.lineage_of("Client 360")["flows"]), 4)
        for about in ("lending.exposure_amount", "lending.column.exposure_amount",
                      "lending exposure_amount column"):
            moved = self.lineage_of(about)["source_column_goes_to"]
            self.assertEqual(moved[0]["into"], "client_360.exposure_total", about)
        summary = self.lineage_of("")
        self.assertEqual(len(summary["flows"]), 4)
        self.assertEqual(summary["published_fields_with_no_feed"]["match_decision"], 12)
        self.assertFalse(self.lineage_of("shoe size")["found"])
        self.assertFalse(Governance(lambda: None, DATA).get_lineage("")["found"])

    def test_check_results_say_whether_they_count(self):
        results = governed(
            portal_rows(), checks={"B239-05": check_row("pass", counts=True),
                                   "B239-12": check_row("fail")},
        ).get_check_results()
        first, second = results["results"]
        self.assertTrue(first["basis"].startswith("counts"))
        self.assertIn("does not count", second["basis"])
        self.assertIn("1 pass, 1 fail, 0 not run. 1 of them count", results["summary"])

    def test_check_results_are_filtered_and_never_invented(self):
        governance = governed(portal_rows())
        ids = lambda about: [r["id"] for r in
                             governance.get_check_results(about)["results"]]
        self.assertEqual(ids("failed"), ["B239-12"])
        self.assertEqual(ids("B239-05"), ["B239-05"])
        self.assertEqual(ids("B239-21"), [])
        self.assertFalse(governed(portal_rows(), checks={})
                         .get_check_results()["found"])
        self.assertFalse(Governance(lambda: None, DATA).get_check_results()["found"])

    def test_a_rule_shows_its_last_check(self):
        governance = governed(portal_rows())
        one = lambda about: governance.get_quality_rules(about)["rules"][0]
        self.assertEqual(one("B239-12")["last_check"]["outcome"], "FAIL")
        self.assertEqual(one("B239-09")["last_check"], "no check has been run")
        self.assertIn("a person", one("B239-22")["last_check"])

    def test_no_rule_is_approved_without_the_portal(self):
        governance = Governance(lambda: None, DATA)
        for rule in governance.get_quality_rules()["rules"]:
            self.assertEqual(rule["status"], NO_PORTAL)
        self.assertEqual(
            governance.get_concept("Holding")["concept"]["status"], NO_PORTAL)

    def test_holdings_are_only_affected_by_exposure(self):
        kind = "Field of a counted holding (to check)"
        self.assertIn(kind, self.governance.what_is_affected("Exposure")["affected"])
        other = self.governance.what_is_affected("Legal name")["affected"]
        self.assertNotIn(kind, other)
        self.assertIn("golden_client.legal_name", other["Field"])


class ServerTest(unittest.IsolatedAsyncioTestCase):
    async def test_tools_answer_and_calls_are_logged(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "calls.jsonl"
            root = Path(folder)
            (root / "policy").mkdir()
            (root / "policy/p.md").write_text("Exposure is reviewed daily by risk.")
            (root / "register.csv").write_text(
                "file,title,access,status\npolicy/p.md,Policy,open,draft\n")
            documents = DocumentSearch(
                FolderLibrary(root), lambda texts: [[1.0]] * len(texts), root / "cache")
            app = server.build(governed(portal_rows()), log, documents)
            calls = [
                ("find_term", {"query": "Exposure"}),
                ("describe_field", {"field": "golden_client.tax_id"}),
                ("get_concept", {"name": "Holding"}),
                ("get_quality_rules", {"about": "B239-05"}),
                ("get_check_results", {"about": ""}),
                ("get_element_sources", {"element": "Tax ID"}),
                ("get_lineage", {"about": "client_360.exposure_total"}),
                ("what_is_affected", {"term": "Exposure"}),
                ("list_open_questions", {}),
                ("search_documents", {"query": "exposure review"}),
                ("list_documents", {}),
            ]
            async with Client(app) as client:
                listed = (await client.list_tools()).tools
                self.assertEqual({t.name for t in listed}, {c[0] for c in calls})
                for name, arguments in calls:
                    result = await client.call_tool(name, arguments)
                    body = json.loads(result.content[0].text)
                    self.assertTrue(body["found"], name)
                    self.assertIn('"status"', result.content[0].text, name)
            logged = [json.loads(line)["tool"] for line in log.read_text().splitlines()]
            self.assertEqual(logged, [c[0] for c in calls])


class PortalAccessTest(unittest.TestCase):
    """Runs against the real portal database. Skipped when it is not there."""

    @classmethod
    def setUpClass(cls):
        if portal_status.load() is None:
            raise unittest.SkipTest("approval portal not reachable")

    def test_reads_term_status(self):
        self.assertEqual(len(portal_status.load()), len(DATA["glossary"]["terms"]))

    def test_reads_review_status(self):
        self.assertEqual(set(portal_status.load_items()),
                         set(Governance(lambda: None).items))

    def test_reads_flows(self):
        flows = portal_status.load_flows()
        self.assertTrue(all(i.startswith("flow:") for i in flows))

    def test_reads_check_results(self):
        self.assertIsNotNone(portal_status.load_checks())

    def test_reads_sources_and_mappings(self):
        mappings, scan = portal_status.load_sources()
        self.assertEqual(
            {(m["source_id"], m["column"]) for m in mappings},
            {(s["source_id"], c["name"]) for s in scan for c in s["columns"]})

    def test_cannot_read_users_or_change_anything(self):
        for statement in (
            "SELECT password_hash FROM users",
            "SELECT * FROM log",
            "SELECT history FROM terms",
            "SELECT history FROM items",
            "DELETE FROM check_results",
            "DELETE FROM source_scans",
            "UPDATE items SET approved = statement WHERE false",
            "UPDATE terms SET status = 'approved' WHERE false",
            "INSERT INTO log (username, action) VALUES ('x', 'x')",
            "CREATE TABLE gov_mcp_probe (x int)",
        ):
            with self.subTest(statement), portal_status.connect(autocommit=True) as conn:
                # the login can switch this off itself, so the grants must hold alone
                conn.execute("SET default_transaction_read_only = off")
                with self.assertRaises(portal_status.psycopg.errors.InsufficientPrivilege):
                    conn.execute(statement)


class FreshTest(unittest.TestCase):
    """The assistant must notice a changed file without a restart."""

    def setUp(self):
        import tempfile
        from pathlib import Path
        self.dir = tempfile.TemporaryDirectory()
        self.file = Path(self.dir.name) / "rules.yaml"
        self.file.write_text("one")
        self.made = []

    def tearDown(self):
        self.dir.cleanup()

    def make(self):
        text = self.file.read_text()
        if text == "broken":
            raise ValueError("Broken references: x")
        self.made.append(text)
        return type("G", (), {"text": text})()

    def fresh(self):
        from governance import Fresh
        return Fresh(self.make, lambda: [self.file])

    def test_nothing_is_rebuilt_while_the_files_are_unchanged(self):
        g = self.fresh()
        g.text, g.text
        self.assertEqual(self.made, ["one"])

    def test_a_changed_file_is_picked_up_on_the_next_call(self):
        import os
        g = self.fresh()
        self.assertEqual(g.text, "one")
        self.file.write_text("two")
        os.utime(self.file, ns=(1, self.file.stat().st_mtime_ns + 5_000_000))
        self.assertEqual(g.text, "two")

    def test_a_file_that_does_not_build_keeps_the_last_good_answers(self):
        import os
        g = self.fresh()
        self.file.write_text("broken")
        os.utime(self.file, ns=(1, self.file.stat().st_mtime_ns + 5_000_000))
        self.assertEqual(g.text, "one")
        self.assertIn("Broken references", g.problem)
        self.file.write_text("fixed")
        os.utime(self.file, ns=(1, self.file.stat().st_mtime_ns + 9_000_000))
        self.assertEqual(g.text, "fixed")
        self.assertIsNone(g.problem)



if __name__ == "__main__":
    unittest.main()
