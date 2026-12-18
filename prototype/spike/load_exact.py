"""Load the four synthetic source files into PostgreSQL.

Matching is on exact Tax ID only. Amounts stay in their own currency.
The database is a throwaway spike: every run drops and rebuilds the tables,
inside one transaction.
"""

import argparse
import csv
import sys
from pathlib import Path

from db import connect, reset_schema

COUNT_QUERIES = {
    "golden_client": "SELECT count(*) FROM golden_client",
    "client_crosswalk": "SELECT count(*) FROM client_crosswalk",
    "client_360": "SELECT count(*) FROM client_360",
}


def read_rows(path):
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def build_golden(reference_rows):
    """One golden client per distinct non-blank Tax ID, in Tax ID order.

    Returns (golden rows, {tax_id: golden_id}).
    """
    first_row = {}
    for row in reference_rows:
        if row["tax_id"]:
            first_row.setdefault(row["tax_id"], row)

    golden = []
    tax_to_golden = {}
    for number, tax_id in enumerate(sorted(first_row), 1):
        golden_id = f"G-{number:06d}"
        tax_to_golden[tax_id] = golden_id
        golden.append(
            {
                "golden_id": golden_id,
                "tax_id": tax_id,
                "legal_name": first_row[tax_id]["legal_name"],
                "country": first_row[tax_id]["country"],
            }
        )
    return golden, tax_to_golden


def build_crosswalk(
    reference_rows, lending_rows, deposit_rows, trade_rows, tax_to_golden
):
    """One row per source record, with the golden ID and the match reason."""
    crosswalk = []
    with_tax_id = [
        ("reference", "reference_id", reference_rows),
        ("lending", "lending_id", lending_rows),
        ("deposits", "account_id", deposit_rows),
    ]
    for source, id_column, rows in with_tax_id:
        for row in rows:
            golden_id = None
            if not row["tax_id"]:
                reason = "blank_tax_id"
            elif row["tax_id"] in tax_to_golden:
                golden_id = tax_to_golden[row["tax_id"]]
                reason = "exact_tax_id"
            else:
                reason = "no_reference_match"
            crosswalk.append(
                {
                    "source": source,
                    "record_id": row[id_column],
                    "golden_id": golden_id,
                    "match_reason": reason,
                }
            )
    for row in trade_rows:
        crosswalk.append(
            {
                "source": "trade",
                "record_id": row["trade_id"],
                "golden_id": None,
                "match_reason": "no_tax_id_in_source",
            }
        )
    return crosswalk


def build_client_360(lending_rows, deposit_rows, crosswalk):
    """Totals per golden ID and currency. Unmatched rows are left out."""
    golden_of = {
        (row["source"], row["record_id"]): row["golden_id"] for row in crosswalk
    }
    totals = {}

    def total_for(golden_id, currency):
        return totals.setdefault(
            (golden_id, currency),
            {
                "golden_id": golden_id,
                "currency": currency,
                "exposure_total": 0,
                "deposit_total": 0,
                "personal_loan_count": 0,
            },
        )

    for row in lending_rows:
        golden_id = golden_of[("lending", row["lending_id"])]
        if golden_id:
            total = total_for(golden_id, row["currency"])
            total["exposure_total"] += int(row["exposure_amount"])
            if row["product_type"] == "personal":
                total["personal_loan_count"] += 1
    for row in deposit_rows:
        golden_id = golden_of[("deposits", row["account_id"])]
        if golden_id:
            total = total_for(golden_id, row["currency"])
            total["deposit_total"] += int(row["balance_amount"])

    return [totals[key] for key in sorted(totals)]


def write_db(conn, golden_rows, crosswalk_rows, client_rows):
    """Rebuild the three tables. The caller commits."""
    reset_schema(conn)
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO golden_client (golden_id, tax_id, legal_name, country)"
            " VALUES (%s, %s, %s, %s)",
            [
                (r["golden_id"], r["tax_id"], r["legal_name"], r["country"])
                for r in golden_rows
            ],
        )
        cursor.executemany(
            "INSERT INTO client_crosswalk"
            " (source, record_id, golden_id, match_reason)"
            " VALUES (%s, %s, %s, %s)",
            [
                (r["source"], r["record_id"], r["golden_id"], r["match_reason"])
                for r in crosswalk_rows
            ],
        )
        cursor.executemany(
            "INSERT INTO client_360 (golden_id, currency, exposure_total,"
            " deposit_total, personal_loan_count) VALUES (%s, %s, %s, %s, %s)",
            [
                (
                    r["golden_id"],
                    r["currency"],
                    r["exposure_total"],
                    r["deposit_total"],
                    r["personal_loan_count"],
                )
                for r in client_rows
            ],
        )


def main(argv=None):
    parser = argparse.ArgumentParser(description="Load source files by Tax ID.")
    parser.add_argument(
        "--in", dest="folder", required=True, type=Path, help="source folder"
    )
    args = parser.parse_args(argv)

    reference = read_rows(args.folder / "reference.csv")
    lending = read_rows(args.folder / "lending.csv")
    deposits = read_rows(args.folder / "deposits.csv")
    trade = read_rows(args.folder / "trade.csv")

    golden, tax_to_golden = build_golden(reference)
    crosswalk = build_crosswalk(reference, lending, deposits, trade, tax_to_golden)
    client_360 = build_client_360(lending, deposits, crosswalk)

    with connect() as conn:
        write_db(conn, golden, crosswalk, client_360)

    with connect() as conn:
        for table, query in COUNT_QUERIES.items():
            print(f"{table}: {conn.execute(query).fetchone()[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
