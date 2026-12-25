"""Tests against a real PostgreSQL, in the throwaway database workflow_test.

Needs the portal's database running and its .env loaded (see README.md).
"""

import io
import os
import re
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import yaml

WORKFLOW = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORKFLOW))
sys.path.insert(0, str(WORKFLOW.parent / "model"))

READY = bool(os.environ.get("OWNER_DB_PASSWORD"))
TEST_DB = "workflow_test"
PASSWORD = "test-password-123"

if READY:
    import psycopg

    import manage
    import model_tool
    import portal
    import store

    sys.path.insert(0, str(WORKFLOW.parent / "checks"))
    import run_checks


@unittest.skipUnless(READY, "portal .env not loaded")
class PortalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env = mock.patch.dict(os.environ, {"DB_PORT": "5434", "DB_NAME": TEST_DB})
        cls.env.start()
        cls.addClassCleanup(cls.env.stop)
        with manage.owner_connection("workflow") as conn:
            conn.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
            conn.execute(f"CREATE DATABASE {TEST_DB}")

    def setUp(self):
        with manage.owner_connection() as conn:
            conn.execute("DROP SCHEMA public CASCADE")
            conn.execute("CREATE SCHEMA public")
            conn.execute("GRANT USAGE ON SCHEMA public TO PUBLIC")
            manage.init(conn)
            manage.sync_items(conn)
            for username, role, owner in manage.DEMO_USERS:
                manage.add_user(conn, username, role, owner, PASSWORD, iterations=1000)
        self.app = portal.create_app()
        self.app.config["TESTING"] = True

    # helpers -------------------------------------------------------------
    def token(self, client, path="/login"):
        page = client.get(path).get_data(as_text=True)
        return re.search(r'name="csrf" value="([^"]+)"', page).group(1)

    def sign_in(self, username, password=PASSWORD):
        client = self.app.test_client()
        client.post("/login", data={
            "username": username, "password": password,
            "csrf": self.token(client),
        })
        return client

    def post(self, client, path, **data):
        data["csrf"] = self.token(client, "/")
        return client.post(path, data=data, follow_redirects=True)

    def term(self, term_id):
        with store.connect() as conn:
            return store.term(conn, term_id)

    def proposal_id(self, term_id):
        with store.connect() as conn:
            return store.proposals(conn, term_id)[0]["id"]

    def actions(self):
        with store.connect() as conn:
            return [r["action"] for r in conn.execute(
                "SELECT action FROM log WHERE username <> 'model-drafter' ORDER BY id")]

    def propose(self, term_id="legal-name", text="A new definition."):
        steward = self.sign_in("steward")
        self.post(steward, f"/terms/{term_id}/propose", definition=text,
                  reason="clearer", version=self.term(term_id)["version"])
        return self.proposal_id(term_id)

    def decide(self, client, proposal_id, decision, term_id="legal-name", reason=""):
        return self.post(client, f"/terms/{term_id}/proposals/{proposal_id}",
                         decision=decision, reason=reason)

    # sign in -------------------------------------------------------------
    def test_pages_need_a_sign_in(self):
        client = self.app.test_client()
        for path in ("/", "/queue", "/model", "/log", "/terms/lei"):
            response = client.get(path)
            self.assertEqual(response.status_code, 302, path)
            self.assertIn("/login", response.headers["Location"])

    def test_wrong_password_does_not_sign_in(self):
        client = self.sign_in("steward", "wrong-password-123")
        self.assertEqual(client.get("/").status_code, 302)

    def test_user_name_ignores_capitals_and_spaces(self):
        client = self.sign_in("  Steward ")
        self.assertEqual(client.get("/").status_code, 200)

    def test_failed_sign_in_is_logged_without_the_password(self):
        with self.assertLogs(self.app.logger, "WARNING") as logged:
            self.sign_in("steward", "wrong-password-123")
        self.assertIn("'steward' exists", logged.output[0])
        self.assertNotIn("wrong-password-123", logged.output[0])

    def test_form_without_token_is_refused(self):
        steward = self.sign_in("steward")
        response = steward.post("/terms/lei/comment", data={"body": "hi"})
        self.assertEqual(response.status_code, 400)

    def test_every_screen_loads(self):
        for name in ("steward", "approver-onboarding"):
            client = self.sign_in(name)
            for path in ("/", "/?status=proposed", "/queue", "/model", "/log", "/terms/lei"):
                self.assertEqual(client.get(path).status_code, 200, (name, path))

    def test_text_is_escaped(self):
        steward = self.sign_in("steward")
        page = self.post(steward, "/terms/lei/comment", body="<script>x</script>")
        self.assertIn("&lt;script&gt;", page.get_data(as_text=True))
        self.assertNotIn("<script>x", page.get_data(as_text=True))

    # what each role cannot do ---------------------------------------------
    def test_viewer_cannot_comment_propose_decide_or_read_the_log(self):
        proposal = self.propose()
        viewer = self.sign_in("viewer")
        self.assertEqual(self.post(viewer, "/terms/lei/comment", body="x").status_code, 403)
        self.assertEqual(self.post(viewer, "/terms/lei/propose", definition="x",
                                   reason="y", version=1).status_code, 403)
        self.assertEqual(self.decide(viewer, proposal, "approve").status_code, 403)
        self.assertEqual(viewer.get("/log").status_code, 403)

    def test_steward_cannot_decide(self):
        proposal = self.propose()
        steward = self.sign_in("steward")
        self.assertEqual(self.decide(steward, proposal, "approve").status_code, 403)
        self.assertEqual(self.post(steward, "/terms/lei/approve", version=1).status_code, 403)

    def test_approver_cannot_decide_another_owners_term(self):
        proposal = self.propose()
        other = self.sign_in("approver-deposits")
        self.assertEqual(self.decide(other, proposal, "approve").status_code, 403)
        self.assertEqual(self.post(other, "/terms/lei/approve", version=1).status_code, 403)

    def test_approver_cannot_propose(self):
        approver = self.sign_in("approver-onboarding")
        response = self.post(approver, "/terms/lei/propose", definition="x", reason="y", version=1)
        self.assertEqual(response.status_code, 403)

    def test_nobody_decides_their_own_proposal(self):
        proposal = self.propose()
        with manage.owner_connection() as conn:  # the steward changes job
            conn.execute(
                "UPDATE users SET role = 'approver',"
                " owner_role = 'Head of Commercial Onboarding'"
                " WHERE username = 'steward'")
        client = self.sign_in("steward")
        self.assertEqual(self.decide(client, proposal, "approve").status_code, 403)

    # the flow --------------------------------------------------------------
    def test_propose_and_approve(self):
        proposal = self.propose()
        self.assertEqual(self.term("legal-name")["status"], "proposed")
        self.decide(self.sign_in("approver-onboarding"), proposal, "approve")
        term = self.term("legal-name")
        self.assertEqual((term["status"], term["definition"]), ("approved", "A new definition."))
        self.assertEqual(term["history"][-1]["by"], "approver-onboarding")
        self.assertEqual(self.actions(), ["proposed", "approved"])

    def test_approve_as_it_stands(self):
        approver = self.sign_in("approver-onboarding")
        self.post(approver, "/terms/lei/approve", version=1)
        self.assertEqual(self.term("lei")["status"], "approved")
        self.assertEqual(self.actions(), ["approved"])

    def test_approved_definition_stays_while_a_change_is_pending(self):
        approver = self.sign_in("approver-onboarding")
        self.post(approver, "/terms/legal-name/approve", version=1)
        before = self.term("legal-name")["definition"]
        self.propose()
        term = self.term("legal-name")
        self.assertEqual((term["status"], term["definition"]), ("approved", before))

    def test_reject_and_return_need_a_reason(self):
        proposal = self.propose()
        approver = self.sign_in("approver-onboarding")
        for decision in ("reject", "return"):
            page = self.decide(approver, proposal, decision)
            self.assertIn("Enter a reason", page.get_data(as_text=True))
        self.decide(approver, proposal, "return", reason="too vague")
        self.assertEqual(self.actions(), ["proposed", "returned"])

    def test_only_one_open_proposal(self):
        self.propose()
        steward = self.sign_in("steward")
        page = self.post(steward, "/terms/legal-name/propose", definition="Another.",
                         reason="r", version=1)
        self.assertIn("already has an open proposal", page.get_data(as_text=True))

    def test_stale_proposal_cannot_be_approved(self):
        proposal = self.propose()
        with manage.owner_connection() as conn:
            conn.execute("UPDATE terms SET version = version + 1 WHERE id = 'legal-name'")
        page = self.decide(self.sign_in("approver-onboarding"), proposal, "approve")
        self.assertIn("changed after this was proposed", page.get_data(as_text=True))
        self.assertEqual(self.term("legal-name")["status"], "proposed")

    def test_blocked_term_needs_its_answer_first(self):
        approver = self.sign_in("approver-lending")
        page = self.post(approver, "/terms/exposure/approve", version=1)
        self.assertIn("waits on open question 5", page.get_data(as_text=True))
        self.assertEqual(self.term("exposure")["status"], "proposed")
        self.post(approver, "/terms/exposure/answer", answer="Outstanding balance.")
        self.post(approver, "/terms/exposure/approve", version=2)
        self.assertEqual(self.term("exposure")["status"], "approved")
        self.assertEqual(self.actions(), ["answered question", "approved"])

    def test_locked_made_up_users_cannot_sign_in_but_named_users_can(self):
        with manage.owner_connection() as conn:
            manage.add_user(conn, "alice", "steward", None, PASSWORD, iterations=1000)
            locked = manage.lock_demo_users(conn)
        self.assertEqual(len(locked), len(manage.DEMO_USERS))
        self.assertNotIn("alice", locked)
        for name in ("steward", "approver-lending"):
            client = self.sign_in(name)
            self.assertEqual(client.get("/").status_code, 302, name)  # sent back to sign-in
        self.assertEqual(self.sign_in("alice").get("/").status_code, 200)
        with store.connect() as conn:  # the history still names them
            self.assertIsNotNone(store.find_user(conn, "steward"))

    # the record ------------------------------------------------------------
    def test_app_user_cannot_rewrite_the_log_or_add_users(self):
        self.propose()
        for statement in (
            "DELETE FROM log", "UPDATE log SET username = 'x'", "TRUNCATE log",
            "DELETE FROM comments", "UPDATE users SET role = 'steward'",
        ):
            with store.connect() as conn:
                with self.assertRaises(psycopg.errors.InsufficientPrivilege, msg=statement):
                    conn.execute(statement)

    def test_running_init_again_keeps_decisions(self):
        self.post(self.sign_in("approver-onboarding"), "/terms/lei/approve", version=1)
        with manage.owner_connection() as conn:
            self.assertFalse(manage.init(conn))
        self.assertEqual(self.term("lei")["status"], "approved")

    def test_sync_updates_unapproved_terms_and_keeps_the_record(self):
        self.post(self.sign_in("approver-onboarding"), "/terms/lei/approve", version=1)
        proposal = self.propose()
        with manage.owner_connection() as conn:
            conn.execute("UPDATE terms SET definition = 'Old text.'"
                         " WHERE id IN ('lei', 'legal-name')")
            conn.execute("DELETE FROM terms WHERE id = 'product-trust-score'")
            added, changed, approved = manage.sync(conn)
        self.assertEqual((added, changed, approved),
                         (["product-trust-score"], ["legal-name"], ["lei"]))
        self.assertEqual(self.term("lei")["definition"], "Old text.")
        self.assertNotEqual(self.term("legal-name")["definition"], "Old text.")
        # the proposal was made against the old text, so it cannot be approved
        page = self.decide(self.sign_in("approver-onboarding"), proposal, "approve")
        self.assertIn("changed after this was proposed", page.get_data(as_text=True))
        with manage.owner_connection() as conn:
            self.assertEqual(manage.sync(conn), ([], [], ["lei"]))

    def test_export_passes_the_model_check(self):
        self.post(self.sign_in("approver-onboarding"), "/terms/lei/approve", version=1)
        out = io.StringIO()
        with redirect_stdout(out):
            manage.main(["export"])
        glossary = yaml.safe_load(out.getvalue())
        model = model_tool._load(model_tool.MODEL_PATH)
        self.assertEqual(model_tool.glossary_errors(glossary, model), [])
        lei = next(t for t in glossary["terms"] if t["id"] == "lei")
        self.assertEqual(lei["status"], "approved")

    def test_backup_restores_the_same_record(self):
        proposal = self.propose()
        self.post(self.sign_in("steward"), "/terms/legal-name/comment", body="see note")
        self.decide(self.sign_in("approver-onboarding"), proposal, "approve")

        def compose(*args, **kwargs):
            return subprocess.run(
                ["docker", "compose", "exec", "-T", "db", *args], cwd=WORKFLOW,
                check=True, capture_output=True, **kwargs).stdout

        def contents(dbname):
            with manage.owner_connection(dbname) as conn:
                return {
                    t: conn.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall()
                    for t in ("terms", "proposals", "comments", "items", "log")
                }

        dump = compose("pg_dump", "-U", "workflow_owner", "-d", TEST_DB)
        restored = "workflow_restore_test"
        with manage.owner_connection("workflow") as conn:
            conn.execute(f"DROP DATABASE IF EXISTS {restored} WITH (FORCE)")
            conn.execute(f"CREATE DATABASE {restored}")
        compose("psql", "-q", "-v", "ON_ERROR_STOP=1", "-U", "workflow_owner",
                "-d", restored, input=dump)
        self.assertEqual(contents(restored), contents(TEST_DB))

    # concepts, relations and rules ----------------------------------------
    RULE = "rule:B239-05"
    RULE_OWNER = "approver-lending"

    def item(self, item_id=RULE):
        with store.connect() as conn:
            return store.item(conn, item_id)

    def act_on(self, name, action, item_id=RULE, **data):
        data.setdefault("version", self.item(item_id)["version"])
        return self.post(self.sign_in(name), f"/review/{item_id}/{action}", **data)

    def submit(self, item_id=RULE, **data):
        data.setdefault("statement", self.item(item_id)["statement"])
        data.setdefault("owner", self.item(item_id)["owner"])
        return self.act_on("steward", "submit", item_id, **data)

    def approve_item(self, item_id=RULE, name=RULE_OWNER):
        return self.act_on(name, "decide", item_id, decision="approve", reason="")

    def drafts(self, **wording):
        """The drafts from the files, with some reworded."""
        drafts = manage.review_drafts()
        for draft in drafts:
            if draft["id"] in wording:
                draft["statement"] = wording[draft["id"]]
        return drafts

    def sync_items(self, **wording):
        with manage.owner_connection() as conn:
            return manage.sync_items(conn, self.drafts(**wording))

    def test_every_item_has_an_owner_who_can_sign_in(self):
        with store.connect() as conn:
            items, roles = store.items(conn), store.owner_roles(conn)
        self.assertEqual(len(items), 90)
        self.assertEqual({i["state"] for i in items}, {"drafted"})
        self.assertEqual([i["id"] for i in items if i["owner"] not in roles], [])

    def test_review_screens_load(self):
        for name in ("viewer", "steward", self.RULE_OWNER):
            client = self.sign_in(name)
            for path in ("/review", "/review?kind=concept", f"/review/{self.RULE}",
                         "/review/concept:Exposure", "/queue"):
                self.assertEqual(client.get(path).status_code, 200, (name, path))
        self.assertEqual(client.get("/review/rule:none").status_code, 404)

    def test_the_model_account_cannot_sign_in_or_decide(self):
        with manage.owner_connection() as conn:  # even with a known password
            conn.execute("UPDATE users SET password_hash = %s WHERE username = 'model-drafter'",
                         (store.hash_password(PASSWORD, 1000),))
        self.assertEqual(self.sign_in("model-drafter").get("/").status_code, 302)
        with store.connect() as conn:
            drafter = store.find_user(conn, "model-drafter")
            for action, args in (
                (store.submit_item, ("new", "Data Management Lead", "", 1)),
                (store.reject_item, ("no", 1)),
                (store.decide_item, ("approve", "", 1)),
            ):
                with self.assertRaises(store.Forbidden):
                    action(conn, drafter, self.RULE, *args)

    def test_a_draft_cannot_reach_approval_without_a_steward(self):
        page = self.approve_item()
        self.assertIn("A steward has to check", page.get_data(as_text=True))
        self.assertIsNone(self.item()["approved"])

    def test_check_then_approve(self):
        self.submit()
        self.approve_item()
        item = self.item()
        self.assertEqual((item["state"], item["approved"]), ("approved", item["statement"]))
        self.assertEqual([h["by"] for h in item["history"]], ["steward", self.RULE_OWNER])
        self.assertEqual(self.actions()[-2:], ["checked and submitted", "approved"])

    def test_steward_can_correct_the_wording_and_owner(self):
        self.submit(statement="Better wording.", owner="Data Management Lead")
        other = self.approve_item()
        self.assertEqual(other.status_code, 403)
        self.approve_item(name="approver-data")
        self.assertEqual(self.item()["approved"], "Better wording.")
        self.assertEqual(self.actions()[-2], "corrected and submitted")

    def test_only_the_right_roles_act_on_items(self):
        self.assertEqual(self.act_on("viewer", "reject", reason="x").status_code, 403)
        self.assertEqual(self.act_on(self.RULE_OWNER, "submit", statement="x",
                                     owner="Data Management Lead").status_code, 403)
        self.submit()
        self.assertEqual(self.approve_item(name="steward").status_code, 403)
        self.assertEqual(self.approve_item(name="approver-deposits").status_code, 403)

    def test_returned_item_goes_back_to_the_steward(self):
        self.submit()
        page = self.act_on(self.RULE_OWNER, "decide", decision="return", reason="")
        self.assertIn("Enter a reason", page.get_data(as_text=True))
        self.act_on(self.RULE_OWNER, "decide", decision="return", reason="unclear")
        self.assertEqual(self.item()["state"], "drafted")

    def test_rejected_wording_is_not_drafted_again(self):
        first = self.item()["statement"]
        self.act_on("steward", "reject", reason="not what BCBS says")
        self.assertEqual(self.item()["state"], "rejected")
        self.assertEqual(self.sync_items(), ([], []))
        self.assertEqual(self.sync_items(**{self.RULE: "A new reading."}),
                         ([], [self.RULE]))
        self.assertEqual(self.item()["state"], "drafted")
        self.assertEqual(self.sync_items(**{self.RULE: first}), ([], []))

    def test_approved_wording_stays_until_the_new_one_is_approved(self):
        self.submit()
        self.approve_item()
        approved = self.item()["approved"]
        self.sync_items(**{self.RULE: "A new reading."})
        item = self.item()
        self.assertEqual((item["state"], item["approved"]), ("drafted", approved))
        self.act_on("steward", "reject", reason="no")
        item = self.item()
        self.assertEqual((item["state"], item["statement"]), ("approved", approved))

    def test_a_draft_reworded_after_opening_cannot_be_approved(self):
        self.submit()
        seen = self.item()["version"]
        self.sync_items(**{self.RULE: "Changed underneath."})
        page = self.act_on(self.RULE_OWNER, "decide", decision="approve",
                           reason="", version=seen)
        self.assertIn("changed since you opened it", page.get_data(as_text=True))
        self.assertIsNone(self.item()["approved"])

    def test_check_results_are_shown_and_cannot_be_changed(self):
        with store.connect() as conn:
            conn.execute(
                "INSERT INTO check_results (rule_id, outcome, counts, detail,"
                " tests, not_tested) VALUES ('B239-05', 'fail', false,"
                " 'Off by 3.', 'Totals.', 'Accounts.')")
        client = self.sign_in("viewer")
        for path in ("/checks", f"/review/{self.RULE}"):
            page = client.get(path).get_data(as_text=True)
            self.assertIn("Off by 3.", page, path)
            self.assertIn("does not count", page.lower(), path)
        for statement in ("DELETE FROM check_results",
                          "UPDATE check_results SET outcome = 'pass'"):
            with store.connect() as conn:
                with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                    conn.execute(statement)

    RESULT = {"rule_id": "SOP-21", "outcome": "fail", "counts": True, "detail": "d",
              "tests": "t", "not_tested": "n"}

    def test_a_breach_opens_one_incident_and_not_a_second_while_it_is_open(self):
        incident = [("SOP-21", "golden_client.tax_id", "P1", "3.0% to 6.0% (+3.0 points).")]
        with store.connect() as conn:
            first = run_checks.record(conn, [self.RESULT], [("golden_client.tax_id", 200, 12)],
                                      incident)
            again = run_checks.record(conn, [self.RESULT], [("golden_client.tax_id", 200, 14)],
                                      incident)
            self.assertEqual([a for _, a in first], ["golden_client.tax_id"])
            self.assertEqual(again, [])
            self.assertEqual(conn.execute("SELECT count(*) AS n FROM dq_incidents").fetchone()["n"], 1)
            self.assertEqual(run_checks.previous_measures(conn)["golden_client.tax_id"], (200, 14))

    def test_recording_is_all_or_nothing(self):
        bad = [("golden_client.tax_id", 5, 9)]   # more nulls than rows: the database refuses
        with store.connect() as conn:
            with self.assertRaises(psycopg.errors.CheckViolation):
                run_checks.record(conn, [self.RESULT], bad, [])
            self.assertEqual(conn.execute("SELECT count(*) AS n FROM check_results").fetchone()["n"], 0)

    def test_the_app_user_cannot_change_or_close_incidents_or_measures(self):
        with store.connect() as conn:
            run_checks.record(conn, [self.RESULT], [("a.b", 1, 0)],
                              [("SOP-21", "a.b", "P1", "x")])
            for statement in ("UPDATE dq_incidents SET state = 'closed'", "DELETE FROM dq_incidents",
                              "UPDATE quality_measures SET nulls = 0", "DELETE FROM quality_measures"):
                with self.assertRaises(psycopg.errors.InsufficientPrivilege, msg=statement):
                    conn.execute(statement)

    def test_closing_is_logged_with_who_and_why_and_allows_a_new_incident(self):
        incident = [("SOP-21", "a.b", "P1", "x")]
        with store.connect() as conn:
            (number, _), = run_checks.record(conn, [self.RESULT], [], incident)
        with manage.owner_connection() as owner:
            with self.assertRaises(SystemExit):
                manage.close_incident(owner, number, "steward", "  ")
            self.assertIn("Closed incident", manage.close_incident(owner, number, "steward", "Fixed at source."))
            with self.assertRaises(SystemExit):
                manage.close_incident(owner, number, "steward", "again")
        with store.connect() as conn:
            self.assertTrue(run_checks.record(conn, [self.RESULT], [], incident))
            logged = conn.execute("SELECT * FROM log WHERE action = 'closed incident'").fetchone()
        self.assertEqual((logged["username"], logged["item_id"]), ("steward", "SOP-21"))

    def test_the_checks_page_lists_incidents(self):
        with store.connect() as conn:
            run_checks.record(conn, [self.RESULT], [], [("SOP-21", "golden_client.tax_id", "P1",
                                                          "3.0% to 6.0% (+3.0 points).")])
        page = self.sign_in("viewer").get("/checks").get_data(as_text=True)
        for text in ("Data quality incidents", "golden_client.tax_id", "P1", "+3.0 points"):
            self.assertIn(text, page)
        self.assertIn('/review/rule:SOP-21"', page)

    def test_source_scans_are_shown_and_cannot_be_changed(self):
        client = self.sign_in("viewer")
        self.assertIn("Nothing has been scanned", client.get("/sources").get_data(as_text=True))
        with store.connect() as conn:
            conn.execute(
                "INSERT INTO source_scans (source_id, name, type, owner, leaves_by,"
                " frequency, row_count, columns) VALUES ('a', 'Old system', 'legacy',"
                " 'Head of deposits', 'CSV file', 'daily', 4, '[{\"name\": \"tax_id\","
                " \"type\": \"text\", \"blank\": 1, \"distinct\": 3, \"repeated\": 0}]')")
        page = client.get("/sources").get_data(as_text=True)
        for text in ("Old system", "tax_id", "Head of deposits"):
            self.assertIn(text, page)
        for statement in ("DELETE FROM source_scans",
                          "UPDATE source_scans SET row_count = 0"):
            with store.connect() as conn:
                with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                    conn.execute(statement)

    def test_lineage_shows_declared_flows_with_business_terms(self):
        self.assertEqual(self.app.test_client().get("/lineage").status_code, 302)
        page = self.sign_in("viewer").get("/lineage").get_data(as_text=True)
        for text in ("Lending system", "Client 360 product", "exposure_amount",
                     "Corporate Legal Name", "declared", "No feed declared"):
            self.assertIn(text, page)
        self.assertIn("Nothing has been scanned", page)

    def test_quality_page_shows_each_attribute_against_the_six_dimensions(self):
        self.assertEqual(self.app.test_client().get("/quality").status_code, 302)
        page = self.sign_in("viewer").get("/quality").get_data(as_text=True)
        for text in ("golden_client", "client_360", "match_decision", "Completeness",
                     "Uniqueness", "asked, <b>not tested</b>", "table-level only: CUS-VAL-01",
                     "B239-09 (program)", "ART-01", "Rules about the whole product", "ART-02"):
            self.assertIn(text, page)
        # every rule named is a review item the reader can open
        self.assertIn('/review/rule:ART-01"', page)

    FLOW = "flow:lending.client360"
    SENDER = "approver-lending"  # owns the Lending system

    def send_flows(self, change=None):
        import lineage  # on the path once the portal app exists
        root = Path(__file__).resolve().parents[2]
        systems, feeds, _ = lineage.read(
            root / "assessment" / "sources.yaml",
            root / "contract" / "customer.odcs.yaml")
        if change:
            change(next(f for f in feeds if f["from"] == "lending"))
        with manage.owner_connection() as conn:
            return manage.sync_items(conn, lineage.drafts(systems, feeds),
                                     keep_submitted=True, by="source-register")

    def check_flow(self, lines=None, name="steward", **data):
        lines = self.item(self.FLOW)["flow"]["columns"] if lines is None else lines
        for field in ("column", "into", "use", "rule"):
            data[field] = [line.get(field, "") for line in lines]
        data.setdefault("how", "spike load")
        data.setdefault("frequency", "on demand")
        return self.act_on(name, "flow", self.FLOW, **data)

    def lineage_page(self):
        return self.sign_in("viewer").get("/lineage").get_data(as_text=True)

    def test_a_flow_needs_a_steward_then_the_sending_systems_owner(self):
        added, _ = self.send_flows()
        self.assertEqual(len(added), 4)
        self.assertIn("declared, not checked", self.lineage_page())
        page = self.approve_item(self.FLOW, self.SENDER)
        self.assertIn("A steward has to check", page.get_data(as_text=True))
        self.assertEqual(self.check_flow(name="viewer").status_code, 403)
        self.check_flow()
        self.assertIn("waiting for the owner", self.lineage_page())
        self.assertEqual(
            self.approve_item(self.FLOW, "approver-deposits").status_code, 403)
        self.approve_item(self.FLOW, self.SENDER)
        item = self.item(self.FLOW)
        self.assertEqual(item["state"], "approved")
        self.assertEqual(item["approved_flow"], item["flow"])
        self.assertIn("owner approved", self.lineage_page())

    def test_a_stewards_correction_is_what_lineage_shows(self):
        self.send_flows()
        lines = self.item(self.FLOW)["flow"]["columns"]
        lines = [l for l in lines if l["column"] != "exposure_amount"]
        lines.append({"column": "borrower_name", "use": "copied",
                      "into": "golden_client.legal_name"})
        self.check_flow(lines, frequency="nightly")
        self.approve_item(self.FLOW, self.SENDER)
        approved = self.item(self.FLOW)["approved_flow"]
        self.assertEqual(approved["frequency"], "nightly")
        self.assertIn("borrower_name", [c["column"] for c in approved["columns"]])
        # sending the unchanged register again does not undo the correction
        self.assertEqual(self.send_flows(), ([], []))
        page = self.lineage_page()
        self.assertIn("nightly", page)
        self.assertNotIn("<code>exposure_amount</code> <small>calculated", page)

    def test_a_line_that_does_not_add_up_is_not_sent(self):
        self.send_flows()
        with store.connect() as conn:
            conn.execute(
                "INSERT INTO source_scans (source_id, name, type, owner, leaves_by,"
                " frequency, row_count, columns) VALUES ('lending', 'Lending system',"
                " 'application', 'Head of Commercial Lending', 'CSV file', 'daily', 4,"
                " '[{\"name\": \"tax_id\", \"blank\": 0}]')")
        good = {"column": "tax_id", "use": "matched",
                "into": "client_360.golden_id"}
        for bad, message in (
                ({**good, "column": "no_such"}, "not found in the last scan"),
                ({**good, "into": "client_360.nothing"}, "not in the contract"),
                ({**good, "use": "guessed"}, "use is one of")):
            page = self.check_flow([bad]).get_data(as_text=True)
            self.assertIn(message, page)
        page = self.check_flow([]).get_data(as_text=True)
        self.assertIn("at least one column", page)
        self.assertEqual(self.item(self.FLOW)["state"], "drafted")
        page = self.submit(self.FLOW).get_data(as_text=True)
        self.assertIn("Change the columns of a flow", page)

    def test_a_rejected_flow_feeds_nothing(self):
        self.send_flows()
        self.check_flow()
        self.act_on(self.SENDER, "decide", self.FLOW, decision="reject",
                    reason="We send nothing.")
        page = self.lineage_page()
        self.assertIn("rejected", page)
        self.assertNotIn("<code>exposure_amount</code> <small>calculated", page)
        self.assertEqual(self.send_flows(), ([], []))

    def test_a_change_to_an_approved_flow_waits_and_can_be_refused(self):
        self.send_flows()
        self.check_flow()
        self.approve_item(self.FLOW, self.SENDER)
        approved = self.item(self.FLOW)["approved_flow"]
        _, redrafted = self.send_flows(lambda f: f.update(frequency="hourly"))
        self.assertEqual(redrafted, [self.FLOW])
        page = self.lineage_page()
        self.assertIn("A change is waiting for review", page)
        self.assertNotIn("hourly", page)
        self.check_flow(frequency="hourly")
        self.assertEqual(self.item(self.FLOW)["state"], "submitted")
        self.act_on(self.SENDER, "decide", self.FLOW, decision="reject",
                    reason="Still on demand.")
        item = self.item(self.FLOW)
        self.assertEqual((item["state"], item["flow"]), ("approved", approved))

    NEW = "flow:general-ledger.client360"

    def add_flow(self, name="steward", lines=None, **data):
        lines = lines or [{"column": "balance", "use": "calculated",
                           "into": "client_360.deposit_total", "rule": "summed"}]
        for field in ("column", "into", "use", "rule"):
            data[field] = [line.get(field, "") for line in lines]
        for field, value in {
                "source": "", "new_source": "General ledger", "target": "client360",
                "new_target": "", "owner": "Head of deposits", "how": "nightly file",
                "frequency": "daily", "basis": "The ledger team says so."}.items():
            data.setdefault(field, value)
        return self.post(self.sign_in(name), "/flows/new", **data)

    def count_flows(self):
        with store.connect() as conn:
            return len(store.flows(conn))

    def test_only_a_steward_adds_a_flow(self):
        for name in ("viewer", "approver-deposits"):
            self.assertEqual(self.sign_in(name).get("/flows/new").status_code, 403)
            self.assertEqual(self.add_flow(name=name).status_code, 403)
        self.assertEqual(self.count_flows(), 0)
        page = self.sign_in("steward").get("/flows/new").get_data(as_text=True)
        self.assertIn("System that sends", page)
        self.assertIn("client_360.exposure_total", page)

    def test_a_flow_added_in_the_portal_goes_to_its_owner(self):
        page = self.add_flow().get_data(as_text=True)
        self.assertIn("Added and sent to the owner", page)
        self.assertIn("added in the portal", page)
        item = self.item(self.NEW)
        self.assertEqual((item["state"], item["owner"], item["checked_by"]),
                         ("submitted", "Head of deposits", "steward"))
        view = self.lineage_page()
        for text in ("General ledger", "waiting for the owner",
                     "The ledger team says so.", "<code>balance</code>"):
            self.assertIn(text, view)
        self.assertEqual(
            self.approve_item(self.NEW, "approver-lending").status_code, 403)
        self.approve_item(self.NEW, "approver-deposits")
        self.assertEqual(self.item(self.NEW)["state"], "approved")
        self.assertIn("owner approved", self.lineage_page())
        self.assertIn("added a flow", self.actions())
        # sending the register leaves it alone
        self.send_flows()
        self.assertEqual(self.item(self.NEW)["state"], "approved")

    def test_a_returned_flow_is_corrected_and_keeps_its_basis(self):
        self.add_flow()
        self.act_on("approver-deposits", "decide", self.NEW, decision="return",
                    reason="It is hourly.")
        lines = self.item(self.NEW)["flow"]["columns"]
        self.check_new(lines, frequency="hourly")
        item = self.item(self.NEW)
        self.assertEqual(item["state"], "submitted")
        self.assertEqual(item["flow"]["basis"],
                         "Added in the portal. The ledger team says so.")
        self.assertIn("hourly", self.lineage_page())

    def check_new(self, lines, **data):
        for field in ("column", "into", "use", "rule"):
            data[field] = [line.get(field, "") for line in lines]
        data.setdefault("how", "nightly file")
        return self.act_on("steward", "flow", self.NEW, **data)

    def test_a_flow_between_other_systems_feeds_no_published_field(self):
        self.add_flow(target="", new_target="Credit risk engine",
                      lines=[{"column": "balance", "use": "copied",
                              "into": "client_360.deposit_total"}])
        item_id = "flow:general-ledger.credit-risk-engine"
        self.assertEqual(self.item(item_id)["state"], "submitted")
        view = self.lineage_page()
        self.assertIn("<code>balance</code> into", view)
        self.assertNotIn("General ledger: <code>balance</code>", view)
        # both new systems can now be picked from the list
        page = self.sign_in("steward").get("/flows/new").get_data(as_text=True)
        self.assertIn('<option value="general-ledger"', page)
        self.assertIn('<option value="credit-risk-engine"', page)

    def test_a_flow_that_does_not_add_up_is_not_added(self):
        good = {"column": "tax_id", "use": "matched",
                "into": "client_360.golden_id"}
        for changes, message in (
                ({"new_source": ""}, "say which system sends"),
                ({"source": "lending"}, "not both"),
                ({"new_source": "Lending system"}, "already in the list"),
                ({"new_source": "", "source": "client360"}, "two different systems"),
                ({"owner": ""}, "owner role that has an approver"),
                ({"basis": ""}, "how you know"),
                ({"frequency": ""}, "how often"),
                ({"lines": [{**good, "into": "client_360.nothing"}]},
                 "not in the contract"),
                ({"lines": [{**good, "column": ""}]}, "at least one column"),
                ({"new_source": "", "source": "lending"}, "already exists")):
            if "already exists" in message:
                self.send_flows()
            page = self.add_flow(**changes).get_data(as_text=True)
            self.assertIn(message, page)
        self.assertEqual(self.count_flows(), 4)  # only the register's
        # what was typed is still on the form
        page = self.add_flow(frequency="").get_data(as_text=True)
        self.assertIn('value="General ledger"', page)
        self.assertIn('value="balance"', page)

    MAP = "mapping:lending.tax_id"

    def draft_mapping(self, element="CDE-003", **options):
        with store.connect() as conn:
            if not store.latest_scan(conn):
                conn.execute(
                    "INSERT INTO source_scans (source_id, name, type, owner,"
                    " leaves_by, frequency, row_count) VALUES ('lending',"
                    " 'Lending system', 'application', 'Head of deposits',"
                    " 'CSV file', 'daily', 4)")
            known = store.elements(conn)
        found = known.get(element)
        owner, basis = store.mapping_owner(found, "Head of deposits")
        draft = {
            "id": self.MAP, "kind": "mapping", "title": "Lending system: tax_id",
            "statement": store.mapping_wording("tax_id", "Lending system", element,
                                               found and found["name"]),
            "element": element, "evidence": [], "owner": owner,
            "owner_basis": basis, "first_batch": False, "open_question": None,
        }
        with manage.owner_connection() as conn:
            return manage.sync_items(conn, [draft], **options)

    def map_to(self, element):
        return self.act_on("steward", "map", self.MAP, element=element)

    def owner_of(self, element):
        with store.connect() as conn:
            name = store.elements(conn)[element]["owner"]
        return next(u for u, _, o in manage.DEMO_USERS if o == name)

    def test_the_register_has_its_25_elements_with_approvers(self):
        with store.connect() as conn:
            elements, roles = store.elements(conn), store.owner_roles(conn)
        self.assertEqual(len(elements), 25)
        self.assertEqual([e for e in elements.values() if e["owner"] not in roles], [])

    def test_a_mapping_needs_a_steward_then_the_elements_owner(self):
        self.draft_mapping("CDE-003")
        owner = self.owner_of("CDE-003")
        page = self.approve_item(self.MAP, owner)
        self.assertIn("A steward has to check", page.get_data(as_text=True))
        self.map_to("CDE-003")
        self.approve_item(self.MAP, owner)
        item = self.item(self.MAP)
        self.assertEqual((item["state"], item["approved_element"]), ("approved", "CDE-003"))

    def test_steward_corrects_the_element_and_the_owner_follows(self):
        self.draft_mapping("CDE-003")
        self.map_to("CDE-004")
        item = self.item(self.MAP)
        self.assertEqual(item["element"], "CDE-004")
        self.assertIn("Tax Identification Number", item["statement"])
        self.assertEqual(self.approve_item(self.MAP, self.owner_of("CDE-003")).status_code, 403)
        self.approve_item(self.MAP, self.owner_of("CDE-004"))
        self.assertEqual(self.item(self.MAP)["approved_element"], "CDE-004")
        # the same suggestion again changes nothing
        self.assertEqual(self.draft_mapping("CDE-003"), ([], []))

    def test_a_mapping_is_chosen_from_the_list_not_typed(self):
        self.draft_mapping()
        page = self.submit(self.MAP, statement="Anything.")
        self.assertIn("Choose the element", page.get_data(as_text=True))
        page = self.map_to("CDE-999")
        self.assertIn("Choose an element", page.get_data(as_text=True))
        self.assertEqual(self.item(self.MAP)["state"], "drafted")

    def test_a_new_suggestion_does_not_overwrite_work_in_progress(self):
        self.draft_mapping("CDE-003")
        self.map_to("CDE-004")
        self.assertEqual(self.draft_mapping("CDE-002", keep_submitted=True), ([], []))
        self.assertEqual(self.item(self.MAP)["element"], "CDE-004")

    def test_refusing_a_new_suggestion_keeps_the_approved_element(self):
        self.draft_mapping("CDE-004")
        self.map_to("CDE-004")
        self.approve_item(self.MAP, self.owner_of("CDE-004"))
        self.draft_mapping("CDE-003")
        self.assertEqual(self.item(self.MAP)["element"], "CDE-003")
        self.act_on("steward", "reject", self.MAP, reason="no")
        item = self.item(self.MAP)
        self.assertEqual((item["state"], item["element"], item["owner"] != ""),
                         ("approved", "CDE-004", True))

    def test_the_gap_report_counts_a_mapping_once_approved(self):
        self.draft_mapping("CDE-004")
        with store.connect() as conn:
            conn.execute(
                "INSERT INTO source_scans (source_id, name, type, owner, leaves_by,"
                " frequency, row_count, columns) VALUES ('lending', 'Lending system',"
                " 'application', 'Head of deposits', 'CSV file', 'daily', 4,"
                " '[{\"name\": \"tax_id\", \"type\": \"text\", \"blank\": 1,"
                " \"distinct\": 3, \"repeated\": 0}]')")
        viewer = self.sign_in("viewer")
        page = viewer.get("/cde/CDE-004").get_data(as_text=True)
        self.assertIn("1 of 1 columns are not reviewed", page)
        self.assertNotIn("one approved source", page)
        self.map_to("CDE-004")
        self.approve_item(self.MAP, self.owner_of("CDE-004"))
        page = viewer.get("/cde/CDE-004").get_data(as_text=True)
        self.assertIn("one approved source", page)
        self.assertIn("1 of 4", page)  # blank, of the rows scanned
        self.assertIn("Source approved", viewer.get("/cde").get_data(as_text=True))

    def test_the_gap_report_page_moved_into_the_critical_data_element_pages(self):
        reply = self.sign_in("viewer").get("/gaps")
        self.assertEqual((reply.status_code, reply.headers["Location"]), (301, "/cde"))

    def test_critical_data_element_list_and_page(self):
        self.assertEqual(self.app.test_client().get("/cde").status_code, 302)
        viewer = self.sign_in("viewer")
        page = viewer.get("/cde").get_data(as_text=True)
        for text in ("Critical data elements", "Tax Identification Number", "CDE-004", "Definition proposed",
                     "No source found yet", "Owner"):
            self.assertIn(text, page)
        one = viewer.get("/cde/CDE-004")
        self.assertEqual(one.status_code, 200)
        page = one.get_data(as_text=True)
        for text in ("Where it is held", "Where it goes", "How its quality is tested",
                     "golden_client.tax_id", "No column is mapped to it yet"):
            self.assertIn(text, page)
        self.assertEqual(viewer.get("/cde/CDE-999").status_code, 404)
        mine = self.sign_in("approver-lending").get("/cde?owner=Head+of+Commercial+Lending")
        self.assertEqual(mine.status_code, 200)

    def test_mapping_screens_load(self):
        self.draft_mapping()
        with store.connect() as conn:
            conn.execute(
                "INSERT INTO source_scans (source_id, name, type, owner, leaves_by,"
                " frequency, row_count, columns) VALUES ('lending', 'Lending system',"
                " 'application', 'Head of deposits', 'CSV file', 'daily', 4,"
                " '[{\"name\": \"tax_id\", \"type\": \"text\", \"blank\": 0,"
                " \"distinct\": 4, \"repeated\": 0}]')")
        steward = self.sign_in("steward")
        self.assertIn("CDE-003", steward.get("/sources").get_data(as_text=True))
        page = steward.get(f"/review/{self.MAP}").get_data(as_text=True)
        self.assertIn("None in the register", page)

    def test_blocked_item_needs_its_answer_first(self):
        item_id = "concept:Exposure"
        self.submit(item_id)
        page = self.approve_item(item_id)
        self.assertIn("waits on open question 5", page.get_data(as_text=True))
        self.act_on(self.RULE_OWNER, "answer", item_id, answer="Outstanding balance.")
        self.approve_item(item_id)
        self.assertEqual(self.item(item_id)["state"], "approved")


if __name__ == "__main__":
    unittest.main()
