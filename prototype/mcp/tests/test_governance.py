import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mcp import Client

import model_test
import portal_status
import server
from library import DocumentSearch, FolderLibrary
from governance import NO_PORTAL, PROPOSED, Governance, waiting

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


def governed(rows):
    return Governance(lambda: rows, DATA)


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

    def test_cannot_read_users_or_change_anything(self):
        for statement in (
            "SELECT password_hash FROM users",
            "SELECT * FROM log",
            "SELECT history FROM terms",
            "UPDATE terms SET status = 'approved' WHERE false",
            "INSERT INTO log (username, action) VALUES ('x', 'x')",
            "CREATE TABLE gov_mcp_probe (x int)",
        ):
            with self.subTest(statement), portal_status.connect(autocommit=True) as conn:
                # the login can switch this off itself, so the grants must hold alone
                conn.execute("SET default_transaction_read_only = off")
                with self.assertRaises(portal_status.psycopg.errors.InsufficientPrivilege):
                    conn.execute(statement)


if __name__ == "__main__":
    unittest.main()
