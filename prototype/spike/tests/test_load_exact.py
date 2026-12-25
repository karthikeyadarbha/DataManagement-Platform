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
        self.load = ("--in", folder.name, "--load-id", "L-TEST",
                     "--load-time", "2026-12-22T06:00:00+00:00")
        self.run_script("load_exact.py", *self.load)
        self.first_tables = self.tables()
        self.run_script("load_exact.py", *self.load)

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
        """The full contents of the four tables, in key order."""
        return [
            self.query("SELECT * FROM match_decision ORDER BY decision_id"),
            self.query("SELECT * FROM golden_client ORDER BY golden_id"),
            self.query("SELECT * FROM client_crosswalk ORDER BY source, record_id"),
            self.query("SELECT * FROM client_360 ORDER BY golden_id, currency"),
        ]

    def test_second_run_gives_the_same_result(self):
        self.assertEqual(self.first_tables, self.tables())

    def test_every_column_of_the_contract_is_in_the_database(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML is not installed in this environment")
        contract = yaml.safe_load((SPIKE.parent / "contract" / "customer.odcs.yaml")
                                  .read_text(encoding="utf-8"))
        for table in contract["schema"]:
            have = {r[0] for r in self.query(
                "SELECT column_name FROM information_schema.columns WHERE table_name = '"
                + table["name"] + "'")}
            want = {p["name"] for p in table["properties"]}
            self.assertEqual(want - have, set(), table["name"])

    def test_the_load_stamps_every_row_with_its_id_and_time(self):
        for table in ("golden_client", "client_crosswalk", "client_360", "match_decision"):
            rows = self.query(f"SELECT DISTINCT load_id, load_time FROM {table}")
            self.assertEqual(len(rows), 1, table)
            self.assertEqual(rows[0][0], "L-TEST")
            self.assertEqual(rows[0][1].isoformat(), "2026-12-22T06:00:00+00:00")

    def test_lei_is_held_by_most_clients_and_is_a_valid_code(self):
        import generate_sources as g
        leis = [r[0] for r in self.query("SELECT lei FROM golden_client")]
        held = [l for l in leis if l is not None]
        self.assertTrue(0 < len(held) < len(leis))
        self.assertTrue(all(g.is_valid_lei(l) for l in held))
        self.assertNotIn("", leis)   # no value is NULL, never an empty text

    def test_the_current_crosswalk_row_is_open_and_dated_at_the_load(self):
        rows = self.query("SELECT DISTINCT valid_to IS NULL, valid_from = load_time"
                          " FROM client_crosswalk")
        self.assertEqual(rows, [(True, True)])

    def test_every_matched_record_but_the_anchor_has_an_auto_match_decision(self):
        decisions = self.query("SELECT decision, decided_by, rule_used FROM match_decision"
                               " GROUP BY 1, 2, 3")
        self.assertEqual(decisions, [("auto_match", "rule-engine", "exact_tax_id")])
        matched = self.query("SELECT count(*) FROM client_crosswalk WHERE golden_id IS NOT NULL")[0][0]
        anchors = self.query("SELECT count(*) FROM golden_client")[0][0]
        self.assertEqual(self.query("SELECT count(*) FROM match_decision")[0][0], matched - anchors)

    def test_personal_exposure_is_part_of_the_exposure_total(self):
        bad = self.query("SELECT count(*) FROM client_360 WHERE personal_exposure_total >"
                         " exposure_total OR (personal_loan_count = 0) <>"
                         " (personal_exposure_total = 0)")
        self.assertEqual(bad[0][0], 0)

    def test_a_figure_has_an_as_of_date_only_where_it_exists(self):
        bad = self.query("SELECT count(*) FROM client_360 WHERE (exposure_total > 0) <>"
                         " (exposure_as_of_date IS NOT NULL) OR (deposit_total > 0) <>"
                         " (deposit_as_of_date IS NOT NULL)")
        self.assertEqual(bad[0][0], 0)
        dates = self.query("SELECT DISTINCT exposure_as_of_date FROM client_360"
                           " WHERE exposure_as_of_date IS NOT NULL")
        self.assertEqual([str(d[0]) for d in dates], ["2026-12-21"])  # T+1: the day before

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
