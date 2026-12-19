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
            return [r["action"] for r in conn.execute("SELECT action FROM log ORDER BY id")]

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
                    for t in ("terms", "proposals", "comments", "log")
                }

        dump = compose("pg_dump", "-U", "workflow_owner", "-d", TEST_DB)
        restored = "workflow_restore_test"
        with manage.owner_connection("workflow") as conn:
            conn.execute(f"DROP DATABASE IF EXISTS {restored} WITH (FORCE)")
            conn.execute(f"CREATE DATABASE {restored}")
        compose("psql", "-q", "-v", "ON_ERROR_STOP=1", "-U", "workflow_owner",
                "-d", restored, input=dump)
        self.assertEqual(contents(restored), contents(TEST_DB))


if __name__ == "__main__":
    unittest.main()
