"""Check a synthetic load against the planted truth, for a throwaway spike.

Results are reported, not enforced: nothing is blocked and nothing is changed.
The check functions are pure. Only main() and read_database() touch files or
the database.
"""

import argparse
import csv
import json
import sys
from pathlib import Path

from db import connect

MIN_RECALL_PERCENT = 90

QUERIES = [
    "SELECT golden_id, tax_id FROM golden_client",
    "SELECT source, record_id, golden_id, match_reason FROM client_crosswalk",
    "SELECT golden_id, currency, exposure_total, deposit_total,"
    " personal_loan_count FROM client_360",
]


def _result(name, passed, detail):
    return {"name": name, "passed": passed, "detail": detail}


def _golden_by_record(crosswalk_rows):
    return {
        (row["source"], row["record_id"]): row["golden_id"]
        for row in crosswalk_rows
    }


def _money(minor_units):
    return f"{minor_units // 100:,}.{minor_units % 100:02d}"


def check_blank_tax(manifest, crosswalk_rows):
    planted = len(manifest["planted"]["blank_tax_ids"])
    found = sum(
        1
        for row in crosswalk_rows
        if row["source"] == "lending"
        and row["golden_id"] is None
        and row["match_reason"] == "blank_tax_id"
    )
    return _result(
        "Blank Tax IDs found", found == planted, f"{found} of {planted} planted"
    )


def check_duplicates(manifest, crosswalk_rows, golden_rows):
    tax_id_of = {c["true_client_id"]: c["tax_id"] for c in manifest["true_clients"]}
    golden_of_tax_id = {row["tax_id"]: row["golden_id"] for row in golden_rows}
    golden_of_record = _golden_by_record(crosswalk_rows)

    duplicates = manifest["planted"]["duplicate_names"]
    linked = 0
    for duplicate in duplicates:
        expected = golden_of_tax_id.get(tax_id_of[duplicate["true_client_id"]])
        actual = golden_of_record.get(
            (duplicate["source"], duplicate["record_id"])
        )
        if expected is not None and actual == expected:
            linked += 1

    planted = len(duplicates)
    percent = 100 * linked // planted if planted else 100
    return _result(
        "Duplicates linked (recall)",
        linked * 100 >= planted * MIN_RECALL_PERCENT,
        f"{linked} of {planted} ({percent}%)",
    )


def check_false_merges(manifest, crosswalk_rows):
    golden_of_record = _golden_by_record(crosswalk_rows)
    clients_of_golden = {}
    golden_of_client = {}
    for client in manifest["true_clients"]:
        client_id = client["true_client_id"]
        golden_of_client[client_id] = set()
        for record in client["records"]:
            golden_id = golden_of_record.get(
                (record["source"], record["record_id"])
            )
            if golden_id is not None:
                clients_of_golden.setdefault(golden_id, set()).add(client_id)
                golden_of_client[client_id].add(golden_id)

    merged = sum(1 for clients in clients_of_golden.values() if len(clients) > 1)
    first, second = (
        golden_of_client[i]
        for i in manifest["planted"]["false_merge_trap"]["true_client_ids"]
    )
    # A trap client with no golden ID at all cannot be shown to be apart.
    apart = bool(first) and bool(second) and not first & second
    trap = "trap clients kept apart" if apart else "trap clients NOT kept apart"
    return _result("False merges", merged == 0 and apart, f"{merged}; {trap}")


def check_personal(manifest, crosswalk_rows):
    golden_of_record = _golden_by_record(crosswalk_rows)
    loans = manifest["planted"]["personal_loans"]
    linked = sum(
        1
        for loan in loans
        if golden_of_record.get((loan["source"], loan["record_id"])) is not None
    )
    return _result(
        "Personal loans linked",
        linked == len(loans),
        f"{linked} of {len(loans)}",
    )


def check_reconciliation(lending_rows, crosswalk_rows, client_rows):
    """Attributed plus unmatched exposure must equal the source, per currency."""
    golden_of_record = _golden_by_record(crosswalk_rows)
    source = {}
    unmatched = {}
    attributed = {}
    for row in lending_rows:
        currency = row["currency"]
        amount = row["exposure_amount"]
        source[currency] = source.get(currency, 0) + amount
        key = ("lending", row["lending_id"])
        # A row missing from the crosswalk is lost, not unmatched.
        if key in golden_of_record and golden_of_record[key] is None:
            unmatched[currency] = unmatched.get(currency, 0) + amount
    for row in client_rows:
        currency = row["currency"]
        attributed[currency] = attributed.get(currency, 0) + row["exposure_total"]

    wrong = []
    for currency in sorted(set(source) | set(attributed)):
        difference = (
            attributed.get(currency, 0)
            + unmatched.get(currency, 0)
            - source.get(currency, 0)
        )
        if difference:
            sign = "+" if difference > 0 else "-"
            wrong.append(f"{currency} off by {sign}{_money(abs(difference))}")

    summary = ", ".join(wrong) if wrong else "all currencies match"
    gap = ", ".join(
        f"{currency} {_money(unmatched.get(currency, 0))}"
        for currency in sorted(source)
    )
    return _result(
        "Reconciliation per currency", not wrong, f"{summary}; unmatched {gap}"
    )


def check_load_counts(reference_rows, crosswalk_rows, golden_rows, all_csv_row_count):
    tax_ids = {row["tax_id"] for row in reference_rows if row["tax_id"]}
    passed = (
        len(golden_rows) == len(tax_ids)
        and len(crosswalk_rows) == all_csv_row_count
    )
    detail = f"golden {len(golden_rows)}; crosswalk {len(crosswalk_rows)}"
    if not passed:
        detail += f" (expected {len(tax_ids)} and {all_csv_row_count})"
    return _result("Load counts", passed, detail)


def check_client_totals(
    manifest, lending_rows, deposit_rows, golden_rows, client_rows
):
    """Every client_360 row must match totals worked out from the source files.

    Which client owns a record comes from the manifest, not from the crosswalk,
    so a wrong link or a wrong sum in the load shows up here.
    """
    tax_id_of_record = {
        (record["source"], record["record_id"]): client["tax_id"]
        for client in manifest["true_clients"]
        for record in client["records"]
    }
    golden_of_tax_id = {row["tax_id"]: row["golden_id"] for row in golden_rows}

    # (golden_id, currency) -> [exposure, deposits, personal loans]
    expected = {}

    def add(source, record_id, currency, position, amount):
        golden_id = golden_of_tax_id.get(tax_id_of_record.get((source, record_id)))
        totals = expected.setdefault((golden_id, currency), [0, 0, 0])
        totals[position] += amount

    for row in lending_rows:
        if row["tax_id"]:  # blank ones are unmatched by design
            add("lending", row["lending_id"], row["currency"], 0,
                row["exposure_amount"])
            if row["product_type"] == "personal":
                add("lending", row["lending_id"], row["currency"], 2, 1)
    for row in deposit_rows:
        if row["tax_id"]:
            add("deposits", row["account_id"], row["currency"], 1,
                row["balance_amount"])

    actual = {
        (row["golden_id"], row["currency"]): [
            row["exposure_total"],
            row["deposit_total"],
            row["personal_loan_count"],
        ]
        for row in client_rows
    }
    keys = set(expected) | set(actual)
    wrong = sorted(
        (key for key in keys if expected.get(key) != actual.get(key)),
        key=lambda key: (key[0] or "", key[1]),
    )
    if wrong:
        golden_id, currency = wrong[0]
        detail = (
            f"{len(wrong)} of {len(keys)} rows differ,"
            f" first {golden_id or 'unknown client'} {currency}"
        )
    else:
        detail = f"{len(keys)} of {len(keys)} rows match"
    return _result("Client totals", not wrong, detail)


def exit_code(results):
    return 0 if all(result["passed"] for result in results) else 1


def format_report(results):
    def line(name, outcome, detail):
        return f"{name:<31}{outcome:<9}{detail}"

    def word(passed):
        return "PASS" if passed else "FAIL"

    lines = [line("Check", "Result", "Detail")]
    lines += [line(r["name"], word(r["passed"]), r["detail"]) for r in results]
    code = exit_code(results)
    lines.append(line("Overall", word(code == 0), f"exit {code}"))
    return "\n".join(lines)


def read_database():
    """Return golden, crosswalk and client_360 rows as lists of dicts."""
    with connect() as conn:
        conn.read_only = True
        tables = []
        for query in QUERIES:
            cursor = conn.execute(query)
            names = [column.name for column in cursor.description]
            tables.append([dict(zip(names, row)) for row in cursor.fetchall()])
    return tables


def _read_csv(path):
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check the spike load.")
    parser.add_argument("--data", required=True, type=Path, help="source folder")
    args = parser.parse_args(argv)

    manifest = json.loads(
        (args.data / "manifest.json").read_text(encoding="utf-8")
    )
    reference, lending, deposits, trade = (
        _read_csv(args.data / f"{name}.csv")
        for name in ("reference", "lending", "deposits", "trade")
    )
    for row in lending:
        row["exposure_amount"] = int(row["exposure_amount"])
    for row in deposits:
        row["balance_amount"] = int(row["balance_amount"])
    golden, crosswalk, client_360 = read_database()

    results = [
        check_blank_tax(manifest, crosswalk),
        check_duplicates(manifest, crosswalk, golden),
        check_false_merges(manifest, crosswalk),
        check_personal(manifest, crosswalk),
        check_reconciliation(lending, crosswalk, client_360),
        check_load_counts(
            reference,
            crosswalk,
            golden,
            len(reference) + len(lending) + len(deposits) + len(trade),
        ),
        check_client_totals(manifest, lending, deposits, golden, client_360),
    ]
    print(format_report(results))
    return exit_code(results)


if __name__ == "__main__":
    sys.exit(main())
