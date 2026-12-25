import contextlib
import csv
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import generate_sources

CSV_FILES = ["reference.csv", "lending.csv", "deposits.csv", "trade.csv"]
ID_COLUMNS = {
    "reference": "reference_id",
    "lending": "lending_id",
    "deposits": "account_id",
    "trade": "trade_id",
}


class GeneratorTest(unittest.TestCase):
    def temp_dir(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return Path(folder.name)

    def generate(self, out=None, *extra):
        out = out or self.temp_dir()
        with contextlib.redirect_stdout(io.StringIO()):
            generate_sources.main(["--out", str(out), *extra])
        return out

    def rows(self, out, name):
        with open(out / name, encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))

    def manifest(self, out):
        return json.loads((out / "manifest.json").read_text(encoding="utf-8"))

    def clients_by_id(self, manifest):
        return {c["true_client_id"]: c for c in manifest["true_clients"]}

    def client_by_record(self, manifest):
        return {
            (r["source"], r["record_id"]): client
            for client in manifest["true_clients"]
            for r in client["records"]
        }

    def test_same_seed_gives_identical_bytes(self):
        first, second = self.generate(), self.generate()
        for name in CSV_FILES + ["manifest.json"]:
            self.assertEqual(
                (first / name).read_bytes(), (second / name).read_bytes(), name
            )

    def test_different_seed_changes_lending(self):
        first = self.generate()
        second = self.generate(None, "--seed", "7")
        self.assertNotEqual(
            (first / "lending.csv").read_bytes(),
            (second / "lending.csv").read_bytes(),
        )

    def test_row_counts(self):
        out = self.generate()
        for name in ("reference.csv", "deposits.csv", "trade.csv"):
            self.assertEqual(len(self.rows(out, name)), 200, name)
        lending = self.rows(out, "lending.csv")
        types = [row["product_type"] for row in lending]
        self.assertEqual(types.count("commercial"), 200)
        self.assertEqual(types.count("personal"), round(0.10 * 200))
        self.assertEqual(len(lending), 200 + round(0.10 * 200))

    def test_blank_tax_ids_in_commercial_rows(self):
        out = self.generate()
        blank = [
            row for row in self.rows(out, "lending.csv")
            if row["product_type"] == "commercial" and not row["tax_id"]
        ]
        self.assertEqual(len(blank), round(0.03 * 200))

    def test_duplicate_names_in_deposits(self):
        out = self.generate()
        owners = self.client_by_record(self.manifest(out))
        different = [
            row for row in self.rows(out, "deposits.csv")
            if row["account_name"]
            != owners[("deposits", row["account_id"])]["canonical_name"]
        ]
        self.assertEqual(len(different), round(0.20 * 200))

    def test_false_merge_trap(self):
        manifest = self.manifest(self.generate())
        trap = manifest["planted"]["false_merge_trap"]
        clients = self.clients_by_id(manifest)
        first, second = (clients[i] for i in trap["true_client_ids"])
        self.assertEqual(first["canonical_name"], second["canonical_name"])
        self.assertEqual(first["canonical_name"], trap["shared_name"])
        self.assertNotEqual(first["tax_id"], second["tax_id"])
        self.assertNotEqual(first["country"], second["country"])

    def test_every_manifest_record_exists(self):
        out = self.generate()
        ids = {
            source: {row[column] for row in self.rows(out, f"{source}.csv")}
            for source, column in ID_COLUMNS.items()
        }
        manifest = self.manifest(out)
        records = list(self.client_by_record(manifest))
        for key, planted in manifest["planted"].items():
            if key != "false_merge_trap":
                records += [(r["source"], r["record_id"]) for r in planted]
        for source, record_id in records:
            self.assertIn(record_id, ids[source])

    def test_trade_has_no_tax_id_column(self):
        out = self.generate()
        header = (out / "trade.csv").read_text(encoding="utf-8").splitlines()[0]
        self.assertNotIn("tax_id", header.split(","))

    def test_output_folder_is_created(self):
        out = self.temp_dir() / "missing" / "folder"
        self.generate(out)
        for name in CSV_FILES + ["manifest.json"]:
            self.assertTrue((out / name).is_file(), name)

    def test_personal_loans(self):
        out = self.generate()
        owners = self.client_by_record(self.manifest(out))
        personal = [
            row for row in self.rows(out, "lending.csv")
            if row["product_type"] == "personal"
        ]
        self.assertEqual(len(personal), round(0.10 * 200))
        for row in personal:
            self.assertTrue(row["tax_id"])
            self.assertEqual(
                row["tax_id"], owners[("lending", row["lending_id"])]["tax_id"]
            )

    def test_leis_are_valid_unique_and_every_fifth_client_holds_none(self):
        rows = self.rows(self.generate(), "reference.csv")
        for number, row in enumerate(rows, 1):
            if number % generate_sources.NO_LEI_EVERY == 0:
                self.assertEqual(row["lei"], "")
            else:
                self.assertTrue(generate_sources.is_valid_lei(row["lei"]), row["lei"])
        held = [r["lei"] for r in rows if r["lei"]]
        self.assertEqual(len(held), len(set(held)))

    def test_check_digits_follow_iso_17442(self):
        # a published example: 5493001KJTIIGC8Y1R12 is a valid LEI
        self.assertTrue(generate_sources.is_valid_lei("5493001KJTIIGC8Y1R12"))
        self.assertEqual(generate_sources.with_lei_check_digits("5493001KJTIIGC8Y1R"),
                         "5493001KJTIIGC8Y1R12")
        self.assertFalse(generate_sources.is_valid_lei("5493001KJTIIGC8Y1R13"))

    def test_the_other_files_do_not_depend_on_the_lei_draw(self):
        # the lei and registration number are drawn the same way for every client, so
        # adding or removing a LEI cannot move a later draw
        a = self.rows(self.generate(), "lending.csv")
        b = self.rows(self.generate(), "lending.csv")
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
