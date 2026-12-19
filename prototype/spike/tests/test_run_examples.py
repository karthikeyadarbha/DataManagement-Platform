"""Tests of the runner with developer-made records, not a steward's examples."""

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import run_examples as rx

HEADER = ",".join(rx.COLUMNS) + "\n"
CLIENT = "1,t,reference,Alpha Ltd,111,,,,A\n"


def sheet(text, encoding="utf-8"):
    folder = tempfile.TemporaryDirectory()
    path = Path(folder.name) / "records.csv"
    path.write_text(HEADER + text, encoding=encoding)
    return folder, path


def verdict(text):
    folder, path = sheet(text)
    with folder:
        result = rx.run_example(rx.read_sheet(path)["1"])
    return result[0].split(":")[0], result[1]


class RunExamplesTest(unittest.TestCase):
    def test_agreed(self):
        self.assertEqual(
            verdict(CLIENT + '1,t,lending,Alpha,111,gbp,"1,000.50",commercial,a\n')[0],
            "AGREED")

    def test_caught_and_amounts_shown(self):
        result, found = verdict(
            CLIENT + "1,t,lending,Alpha,1-1-1,GBP,100,commercial,A\n")
        self.assertEqual(result, "CAUGHT")
        self.assertIn("client A exposure in GBP: you expect 100.00; the load has 0.00",
                      found)

    def test_missed_when_a_deposit_without_a_tax_id_is_dropped(self):
        result, found = verdict(CLIENT + "1,t,deposits,Alpha,,GBP,500,,A\n")
        self.assertEqual(result, "MISSED")
        self.assertEqual(len(found), 2)

    def test_bad_rows_name_the_row(self):
        for text, expected in (
            ("1,t,loans,X,1,GBP,1,commercial,A\n", "row 2: source"),
            (CLIENT + "1,t,lending,X,111,GBP,ten,commercial,A\n", "row 3: 'ten'"),
            (CLIENT + "1,t,lending,X,111,GBP,1,commercial,B\n", "row 3: client B"),
        ):
            folder, path = sheet(text)
            with folder, self.assertRaisesRegex(rx.SheetError, expected):
                rx.read_sheet(path)

    def test_empty_sheet_and_spreadsheet_byte_mark(self):
        folder, path = sheet("", encoding="utf-8-sig")
        with folder, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(rx.main([str(path)]), 2)
        self.assertIn("No examples", out.getvalue())


if __name__ == "__main__":
    unittest.main()
