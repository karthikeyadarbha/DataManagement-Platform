import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SPIKE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SPIKE))

import db
import load_exact

TEST_DB = "spike_test"


def reference_row(reference_id, tax_id, name="Acme, Ltd"):
    return {
        "reference_id": reference_id,
        "legal_name": name,
        "country": "GB",
        "tax_id": tax_id,
    }


def lending_row(lending_id, tax_id, amount, currency="GBP", product="commercial"):
    return {
        "lending_id": lending_id,
        "tax_id": tax_id,
        "exposure_amount": str(amount),
        "currency": currency,
        "product_type": product,
    }


class LoadUnitTest(unittest.TestCase):
    def test_golden_clients_numbered_in_tax_id_order(self):
        golden, tax_to_golden = load_exact.build_golden(
            [
                reference_row("R-1", "300"),
                reference_row("R-2", "100"),
                reference_row("R-3", "300"),
                reference_row("R-4", "200"),
            ]
        )
        self.assertEqual([g["tax_id"] for g in golden], ["100", "200", "300"])
        self.assertEqual(
            tax_to_golden,
            {"100": "G-000001", "200": "G-000002", "300": "G-000003"},
        )

    def test_blank_tax_id_gets_no_golden_id(self):
        golden, tax_to_golden = load_exact.build_golden(
            [reference_row("R-1", ""), reference_row("R-2", "100")]
        )
        self.assertEqual(len(golden), 1)
        self.assertNotIn("", tax_to_golden)

    def test_blank_commercial_lending_row_is_unmatched(self):
        crosswalk = load_exact.build_crosswalk(
            [], [lending_row("L-1", "", 5)], [], [], {"100": "G-000001"}
        )
        self.assertEqual(crosswalk[0]["match_reason"], "blank_tax_id")
        self.assertIsNone(crosswalk[0]["golden_id"])

    def test_trade_row_is_unmatched(self):
        crosswalk = load_exact.build_crosswalk(
            [], [], [], [{"trade_id": "T-1"}], {}
        )
        self.assertEqual(crosswalk[0]["match_reason"], "no_tax_id_in_source")
        self.assertIsNone(crosswalk[0]["golden_id"])

    def test_deposit_with_known_tax_id_is_matched(self):
        crosswalk = load_exact.build_crosswalk(
            [], [], [{"account_id": "A-1", "tax_id": "100"}], [],
            {"100": "G-000001"},
        )
        self.assertEqual(crosswalk[0]["match_reason"], "exact_tax_id")
        self.assertEqual(crosswalk[0]["golden_id"], "G-000001")

    def test_exposure_summed_by_client_and_currency(self):
        lending = [
            lending_row("L-1", "100", 10),
            lending_row("L-2", "100", 5, product="personal"),
            lending_row("L-3", "100", 7, currency="USD"),
            lending_row("L-4", "", 99),
        ]
        crosswalk = load_exact.build_crosswalk(
            [], lending, [], [], {"100": "G-000001"}
        )
        rows = load_exact.build_client_360(lending, [], crosswalk)
        self.assertEqual(
            [
                (r["currency"], r["exposure_total"], r["personal_loan_count"])
                for r in rows
            ],
            [("GBP", 15, 1), ("USD", 7, 0)],
        )

    def test_same_name_different_tax_ids_stay_apart(self):
        golden, _ = load_exact.build_golden(
            [reference_row("R-1", "100"), reference_row("R-2", "200")]
        )
        self.assertEqual(len({g["golden_id"] for g in golden}), 2)


@unittest.skipUnless(os.environ.get("SPIKE_DB_PASSWORD"), "SPIKE_DB_PASSWORD not set")
class LoadIntegrationTest(unittest.TestCase):
    """Runs the generator and the loader against the spike_test database."""

    @classmethod
    def setUpClass(cls):
        conn = db.connect(name="postgres")
        try:
            conn.autocommit = True
            found = conn.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s", (TEST_DB,)
            ).fetchone()
            if not found:
                conn.execute("CREATE DATABASE spike_test")
        finally:
            conn.close()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.run_script("generate_sources.py", "--out", folder.name)
        self.run_script("load_exact.py", "--in", folder.name)
        self.first_tables = self.tables()
        self.run_script("load_exact.py", "--in", folder.name)

    def run_script(self, script, *args):
        env = dict(os.environ, SPIKE_DB_NAME=TEST_DB)
        result = subprocess.run(
            [sys.executable, str(SPIKE / script), *args],
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def query(self, sql):
        conn = db.connect(name=TEST_DB)
        try:
            return conn.execute(sql).fetchall()
        finally:
            conn.close()

    def rows(self, name):
        return load_exact.read_rows(self.folder / name)

    def tables(self):
        """The full contents of the three tables, in key order."""
        return [
            self.query("SELECT * FROM golden_client ORDER BY golden_id"),
            self.query("SELECT * FROM client_crosswalk ORDER BY source, record_id"),
            self.query("SELECT * FROM client_360 ORDER BY golden_id, currency"),
        ]

    def test_second_run_gives_the_same_result(self):
        self.assertEqual(self.first_tables, self.tables())

    def test_one_golden_client_per_tax_id(self):
        tax_ids = {r["tax_id"] for r in self.rows("reference.csv") if r["tax_id"]}
        self.assertEqual(
            self.query("SELECT count(*) FROM golden_client")[0][0], len(tax_ids)
        )

    def test_crosswalk_has_every_source_row(self):
        total = sum(
            len(self.rows(f"{name}.csv"))
            for name in ("reference", "lending", "deposits", "trade")
        )
        self.assertEqual(total, 820)
        self.assertEqual(
            self.query("SELECT count(*) FROM client_crosswalk")[0][0], total
        )

    def test_false_merge_trap_stays_apart(self):
        golden_ids = self.query(
            "SELECT golden_id FROM golden_client WHERE legal_name IN"
            " (SELECT legal_name FROM golden_client"
            "  GROUP BY legal_name HAVING count(*) > 1)"
        )
        self.assertEqual(len(set(golden_ids)), 2)

    def test_every_client_360_row_has_a_golden_client(self):
        self.assertGreater(self.query("SELECT count(*) FROM client_360")[0][0], 0)
        orphans = self.query(
            "SELECT count(*) FROM client_360 c LEFT JOIN golden_client g"
            " USING (golden_id) WHERE g.golden_id IS NULL"
        )
        self.assertEqual(orphans[0][0], 0)


if __name__ == "__main__":
    unittest.main()
