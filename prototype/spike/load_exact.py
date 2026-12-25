"""Load the four synthetic source files into PostgreSQL.

Matching is on exact Tax ID only. Amounts stay in their own currency.
The database is a throwaway spike: every run drops and rebuilds the tables,
inside one transaction.
"""

import argparse
import csv
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from db import connect, reset_schema

COUNT_QUERIES = {
    "match_decision": "SELECT count(*) FROM match_decision",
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
                "status": "active",
                "surviving_golden_id": None,
                "tax_id": tax_id,
                "legal_name": first_row[tax_id]["legal_name"],
                "country": first_row[tax_id]["country"],
                # a client holds a LEI or not; a blank value is no value, not an empty text
                "lei": first_row[tax_id].get("lei") or None,
                "registration_number": first_row[tax_id].get("registration_number") or None,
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


def build_match_decisions(crosswalk, reference_rows, tax_to_golden, load_time):
    """One auto_match decision for each non-anchor record that matched a client by Tax ID.

    The anchor is the first reference record of that client. The spike makes no
    steward decision, so there are no steward_match or steward_reject rows, and an
    unmatched record has no pair to decide, so it has no row.
    """
    anchor = {}
    for row in reference_rows:
        if row["tax_id"] in tax_to_golden:
            anchor.setdefault(tax_to_golden[row["tax_id"]], row["reference_id"])
    decisions = []
    for row in crosswalk:
        golden_id = row["golden_id"]
        if golden_id is None or row["record_id"] == anchor[golden_id] and row["source"] == "reference":
            continue
        decisions.append({
            "decision_id": f"D-{len(decisions) + 1:06d}",
            "left_source": "reference", "left_local_client_id": anchor[golden_id],
            "right_source": row["source"], "right_local_client_id": row["record_id"],
            "decision": "auto_match", "rule_used": row["match_reason"], "score": 1,
            "decided_by": "rule-engine", "decided_at": load_time,
        })
    return decisions


def build_client_360(lending_rows, deposit_rows, crosswalk, as_of=None):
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
                "personal_exposure_total": 0,
                "deposit_total": 0,
                "personal_loan_count": 0,
                # the date a figure describes is set only where the figure exists
                "exposure_as_of_date": None,
                "deposit_as_of_date": None,
            },
        )

    for row in lending_rows:
        golden_id = golden_of[("lending", row["lending_id"])]
        if golden_id:
            total = total_for(golden_id, row["currency"])
            total["exposure_total"] += int(row["exposure_amount"])
            total["exposure_as_of_date"] = as_of
            if row["product_type"] == "personal":
                total["personal_loan_count"] += 1
                total["personal_exposure_total"] += int(row["exposure_amount"])
    for row in deposit_rows:
        golden_id = golden_of[("deposits", row["account_id"])]
        if golden_id:
            total = total_for(golden_id, row["currency"])
            total["deposit_total"] += int(row["balance_amount"])
            total["deposit_as_of_date"] = as_of

    return [totals[key] for key in sorted(totals)]


def write_db(conn, golden_rows, crosswalk_rows, client_rows, decision_rows=(),
             load_id="L-TEST", load_time=None):
    """Rebuild the four tables. The caller commits."""
    load_time = load_time or datetime.now(timezone.utc)
    reset_schema(conn)
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO golden_client (golden_id, status, surviving_golden_id, legal_name,"
            " country, tax_id, lei, registration_number, load_id, load_time)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            [
                (r["golden_id"], r["status"], r["surviving_golden_id"], r["legal_name"],
                 r["country"], r["tax_id"], r["lei"], r["registration_number"],
                 load_id, load_time)
                for r in golden_rows
            ],
        )
        cursor.executemany(
            "INSERT INTO client_crosswalk (source, record_id, local_client_id, valid_from,"
            " valid_to, golden_id, match_reason, load_id, load_time)"
            " VALUES (%s, %s, %s, %s, NULL, %s, %s, %s, %s)",
            [
                (r["source"], r["record_id"], r["record_id"], load_time, r["golden_id"],
                 r["match_reason"], load_id, load_time)
                for r in crosswalk_rows
            ],
        )
        cursor.executemany(
            "INSERT INTO match_decision (decision_id, left_source, left_local_client_id,"
            " right_source, right_local_client_id, decision, rule_used, score, decided_by,"
            " decided_at, load_id, load_time)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            [
                (r["decision_id"], r["left_source"], r["left_local_client_id"],
                 r["right_source"], r["right_local_client_id"], r["decision"],
                 r["rule_used"], r["score"], r["decided_by"], r["decided_at"],
                 load_id, load_time)
                for r in decision_rows
            ],
        )
        cursor.executemany(
            "INSERT INTO client_360 (load_id, golden_id, currency, exposure_total,"
            " personal_exposure_total, personal_loan_count, exposure_as_of_date,"
            " deposit_total, deposit_as_of_date, load_time)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            [
                (load_id, r["golden_id"], r["currency"], r["exposure_total"],
                 r["personal_exposure_total"], r["personal_loan_count"],
                 r["exposure_as_of_date"], r["deposit_total"], r["deposit_as_of_date"],
                 load_time)
                for r in client_rows
            ],
        )


def main(argv=None):
    parser = argparse.ArgumentParser(description="Load source files by Tax ID.")
    parser.add_argument(
        "--in", dest="folder", required=True, type=Path, help="source folder"
    )
    parser.add_argument("--load-id", help="the load's ID (default: L-<date and time>)")
    parser.add_argument("--load-time", help="the load's time, ISO 8601 with a zone, so a load"
                                            " can be repeated exactly (default: now)")
    args = parser.parse_args(argv)

    reference = read_rows(args.folder / "reference.csv")
    lending = read_rows(args.folder / "lending.csv")
    deposits = read_rows(args.folder / "deposits.csv")
    trade = read_rows(args.folder / "trade.csv")

    load_time = (datetime.fromisoformat(args.load_time) if args.load_time
                 else datetime.now(timezone.utc))
    if load_time.tzinfo is None:
        parser.error("--load-time needs a zone, for example 2026-12-22T06:00:00+00:00")
    load_id = args.load_id or load_time.strftime("L-%Y%m%d-%H%M%S")
    as_of = (load_time - timedelta(days=1)).date()  # T+1: the figures describe the day before

    golden, tax_to_golden = build_golden(reference)
    crosswalk = build_crosswalk(reference, lending, deposits, trade, tax_to_golden)
    decisions = build_match_decisions(crosswalk, reference, tax_to_golden, load_time)
    client_360 = build_client_360(lending, deposits, crosswalk, as_of)

    with connect() as conn:
        write_db(conn, golden, crosswalk, client_360, decisions, load_id, load_time)

    with connect() as conn:
        for table, query in COUNT_QUERIES.items():
            print(f"{table}: {conn.execute(query).fetchone()[0]}")
    print(f"load {load_id}, figures as of {as_of}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
