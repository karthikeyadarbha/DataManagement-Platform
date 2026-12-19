"""The scan counts correctly and never keeps a source value."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ASSESSMENT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ASSESSMENT))
sys.path.insert(0, str(ASSESSMENT.parent / "workflow"))

import manage
import scan_sources as scanner

SECRETS = ["Zebedee Holdings", "99-7654321", "550000123", "2026-02-27", "Qx"]
EXTRACT = """client_name,tax_id,balance,opened,country
Zebedee Holdings,99-7654321,550000123,2026-02-27,Qx
Zebedee Holdings,,550000123,2026-02-27,Qx
Other Ltd,11-1111111,7,2026-03-01,Qx
"""


class ScanTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def write(self, text, name="a.csv", encoding="utf-8"):
        (self.folder / name).write_bytes(text.encode(encoding))
        return self.folder / name

    def one(self, file="a.csv"):
        source = dict.fromkeys(scanner.KEYS, "x")
        source.update(id="a", type="application", file=file)
        result, = scanner.scan([source], self.folder)
        return result

    def test_counts(self):
        self.write(EXTRACT)
        result = self.one()
        self.assertEqual(result["row_count"], 3)
        columns = {c["name"]: c for c in result["columns"]}
        self.assertEqual(columns["tax_id"], {
            "name": "tax_id", "type": "text", "blank": 1, "distinct": 2,
            "repeated": 0})
        self.assertEqual(columns["client_name"]["repeated"], 2)
        self.assertEqual(columns["balance"]["type"], "integer")
        self.assertEqual(columns["opened"]["type"], "date")

    def test_no_value_is_kept(self):
        self.write(EXTRACT)
        kept = json.dumps(self.one()) + scanner.report([self.one()])
        for value in SECRETS:
            self.assertNotIn(value, kept)

    def test_files_that_could_leak_values_are_refused(self):
        for text in ("Zebedee Holdings,99-7654321\nOther Ltd,1\n",  # no header
                     "name,tax_id\nZebedee Holdings,99-7654321,Qx\n",  # ragged
                     'name\n"Zebedee Holdings\n'):  # quote never closed
            self.write(text)
            result = self.one()
            self.assertIsNotNone(result["problem"], text)
            self.assertEqual(result["columns"], [])
            for value in SECRETS:
                self.assertNotIn(value, json.dumps(result))

    def test_wrong_encoding_is_reported_without_the_bytes(self):
        self.write("name\nZébédée\n", encoding="latin-1")
        self.assertEqual(self.one()["problem"],
                         "The file could not be read as UTF-8 CSV.")

    def test_missing_file_is_listed_as_not_scanned(self):
        result = self.one("nothing.csv")
        self.assertEqual(result["problem"], "The file was not found.")
        self.assertIsNone(result["row_count"])


class RegisterTest(unittest.TestCase):
    def test_owner_roles_have_an_approver(self):
        roles = {owner for _, _, owner in manage.DEMO_USERS}
        sources = scanner.read_register()
        self.assertEqual([s["id"] for s in sources],
                         ["reference", "lending", "deposits", "trade"])
        self.assertEqual([s["owner"] for s in sources if s["owner"] not in roles], [])


if __name__ == "__main__":
    unittest.main()
