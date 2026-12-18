import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import db


class SettingsTest(unittest.TestCase):
    def test_all_variables_set(self):
        settings = db.settings_from_env(
            {
                "SPIKE_DB_HOST": "db.example",
                "SPIKE_DB_PORT": "6000",
                "SPIKE_DB_NAME": "name1",
                "SPIKE_DB_USER": "user1",
                "SPIKE_DB_PASSWORD": "pw1",
            }
        )
        self.assertEqual(
            settings, db.DbSettings("db.example", 6000, "name1", "user1", "pw1")
        )
        self.assertIsInstance(settings.port, int)

    def test_defaults(self):
        settings = db.settings_from_env({"SPIKE_DB_PASSWORD": "pw1"})
        self.assertEqual(
            settings, db.DbSettings("127.0.0.1", 5433, "spike", "spike", "pw1")
        )

    def test_missing_password(self):
        with self.assertRaisesRegex(RuntimeError, "SPIKE_DB_PASSWORD"):
            db.settings_from_env({})


@unittest.skipUnless(os.environ.get("SPIKE_DB_PASSWORD"), "SPIKE_DB_PASSWORD not set")
class DbIntegrationTest(unittest.TestCase):
    def query_one(self, sql):
        conn = db.connect()
        try:
            return conn.execute(sql).fetchone()[0]
        finally:
            conn.close()

    def test_select_one(self):
        self.assertEqual(self.query_one("SELECT 1"), 1)

    def test_server_is_version_16(self):
        self.assertTrue(self.query_one("SHOW server_version").startswith("16"))


if __name__ == "__main__":
    unittest.main()
