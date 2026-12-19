"""Run a steward's examples through the loader and three of the spike checks.

The steward says which client each record belongs to. For each example this
reports where the load disagrees, and whether a check noticed. It uses the
loader's own matching and totalling functions and touches no database.

  python3 run_examples.py                      # examples/records.csv
  python3 run_examples.py path/to/records.csv
"""

import csv
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

from check_load import check_blank_tax, check_client_totals, check_false_merges
from load_exact import build_client_360, build_crosswalk, build_golden

SHEET = Path(__file__).resolve().parent / "examples" / "records.csv"
COLUMNS = ["example", "what_it_tries", "source", "name", "tax_id", "currency",
           "amount", "loan_type", "belongs_to"]
ID_COLUMN = {"reference": "reference_id", "lending": "lending_id",
             "deposits": "account_id", "trade": "trade_id"}
MISSING = "missing tax id"
UNKNOWN = "unknown client"


class SheetError(ValueError):
    pass


def minor_units(text, row):
    try:
        value = Decimal(text.replace(",", "").strip()) * 100
        if value != value.to_integral_value():
            raise InvalidOperation
    except InvalidOperation:
        raise SheetError(f"row {row}: '{text}' is not an amount") from None
    return int(value)


def read_sheet(path):
    """{example: [record]}, or SheetError naming the row to fix."""
    with open(path, encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != COLUMNS:
            raise SheetError("the first row must be: " + ",".join(COLUMNS))
        examples = {}
        for row, record in enumerate(reader, 2):
            if not any((v or "").strip() for v in record.values()):
                continue
            # tax_id is kept exactly as written: stray spaces are a real case
            tax_id = record["tax_id"] or ""
            record = {k: (v or "").strip() for k, v in record.items()}
            record["tax_id"], record["row"] = tax_id, row
            record["source"] = record["source"].lower()
            record["currency"] = record["currency"].upper()
            record["loan_type"] = record["loan_type"].lower()
            owner = record["belongs_to"].lower()
            record["belongs_to"] = owner if owner in (MISSING, UNKNOWN) else owner.upper()
            if record["source"] not in ID_COLUMN:
                raise SheetError(f"row {row}: source must be one of {', '.join(ID_COLUMN)}")
            if not record["example"] or not record["belongs_to"]:
                raise SheetError(f"row {row}: example and belongs_to are needed")
            if record["source"] in ("lending", "deposits"):
                record["minor"] = minor_units(record["amount"], row)
                if not record["currency"]:
                    raise SheetError(f"row {row}: currency is needed")
            if record["source"] == "lending" and record["loan_type"] not in ("commercial", "personal"):
                raise SheetError(f"row {row}: loan_type must be commercial or personal")
            examples.setdefault(record["example"], []).append(record)
    for number, records in examples.items():
        listed = [r["belongs_to"] for r in records if r["source"] == "reference"]
        if len(listed) != len(set(listed)):
            raise SheetError(f"example {number}: give each client one reference row")
        for r in records:
            if r["belongs_to"] in (MISSING, UNKNOWN):
                if r["source"] == "reference":
                    raise SheetError(f"row {r['row']}: a reference row needs a letter")
            elif r["belongs_to"] not in listed:
                raise SheetError(f"row {r['row']}: client {r['belongs_to']} has no reference row")
    return examples


def load(records):
    """Turn one example into source rows and run the loader's own functions."""
    rows = {source: [] for source in ID_COLUMN}
    for record in records:
        record["id"] = f"row{record['row']}"
        item = {ID_COLUMN[record["source"]]: record["id"], "tax_id": record["tax_id"],
                "legal_name": record["name"], "country": "",
                "currency": record["currency"], "product_type": record["loan_type"]}
        if record["source"] == "lending":
            item["exposure_amount"] = record["minor"]
        if record["source"] == "deposits":
            item["balance_amount"] = record["minor"]
        rows[record["source"]].append(item)
    golden, tax_to_golden = build_golden(rows["reference"])
    crosswalk = build_crosswalk(rows["reference"], rows["lending"], rows["deposits"],
                                rows["trade"], tax_to_golden)
    clients = build_client_360(rows["lending"], rows["deposits"], crosswalk)
    return rows, golden, crosswalk, clients


def manifest_from(records):
    """The steward's judgement, in the shape the checks read."""
    clients = {}
    for r in records:
        if r["source"] == "reference":
            clients[r["belongs_to"]] = {"true_client_id": r["belongs_to"],
                                        "tax_id": r["tax_id"], "records": []}
    for r in records:
        if r["belongs_to"] in clients:
            clients[r["belongs_to"]]["records"].append(
                {"source": r["source"], "record_id": r["id"]})
    blanks = [r["id"] for r in records
              if r["source"] == "lending" and r["belongs_to"] == MISSING]
    return {"true_clients": list(clients.values()),
            "planted": {"blank_tax_ids": blanks,
                        "false_merge_trap": {"true_client_ids": list(clients)[:2]}}}


def differences(records, golden, crosswalk, clients):
    """Where the load disagrees with the steward, in plain words."""
    golden_of_tax = {g["tax_id"]: g["golden_id"] for g in golden}
    golden_of_client = {r["belongs_to"]: golden_of_tax.get(r["tax_id"])
                        for r in records if r["source"] == "reference"}
    letter_of = {}
    for letter, golden_id in golden_of_client.items():
        if golden_id:
            letter_of.setdefault(golden_id, []).append(letter)
    got = {(c["source"], c["record_id"]): c["golden_id"] for c in crosswalk}

    found, expected = [], {}
    for r in records:
        actual = got[(r["source"], r["id"])]
        wanted = golden_of_client.get(r["belongs_to"])
        shared = len(letter_of.get(actual, [])) > 1
        if r["belongs_to"] in golden_of_client:
            where = "attached to no client" if actual is None else (
                "merged with another client" if shared else "attached to another client")
            if actual is None or actual != wanted or shared:
                found.append(f"row {r['row']} ({r['source']} '{r['name']}'): you said"
                             f" client {r['belongs_to']}; it was {where}")
        elif actual is not None:
            found.append(f"row {r['row']} ({r['source']} '{r['name']}'): you said"
                         f" {r['belongs_to']}; it was attached to a client")
        if r["belongs_to"] in golden_of_client and r["source"] in ("lending", "deposits"):
            total = expected.setdefault((r["belongs_to"], r["currency"]), [0, 0])
            total[r["source"] == "deposits"] += r["minor"]

    actual = {}
    for row in clients:
        for letter in letter_of.get(row["golden_id"], []):
            actual[(letter, row["currency"])] = [row["exposure_total"], row["deposit_total"]]
    for key in sorted(set(expected) | set(actual)):
        want, have = expected.get(key, [0, 0]), actual.get(key, [0, 0])
        for name, w, h in zip(("exposure", "deposits"), want, have):
            if w != h:
                found.append(f"client {key[0]} {name} in {key[1]}: you expect"
                             f" {w / 100:,.2f}; the load has {h / 100:,.2f}")
    return found


def run_example(records):
    rows, golden, crosswalk, clients = load(records)
    manifest = manifest_from(records)
    checks = [check_blank_tax(manifest, crosswalk)]
    if len(manifest["true_clients"]) > 1:  # needs two clients to keep apart
        checks.append(check_false_merges(manifest, crosswalk))
    checks.append(check_client_totals(
        manifest, rows["lending"], rows["deposits"], golden, clients))
    found = differences(records, golden, crosswalk, clients)
    failed = [c["name"] for c in checks if not c["passed"]]
    if found and not failed:
        verdict = "MISSED: the load is wrong by your judgement and no check noticed"
    elif found:
        verdict = "CAUGHT: the load is wrong by your judgement and a check noticed"
    elif failed:
        verdict = "FALSE ALARM: the load is as you expect but a check failed"
    else:
        verdict = "AGREED: the load is as you expect and the checks pass"
    return verdict, found, checks


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    try:
        examples = read_sheet(args[0] if args else SHEET)
    except (SheetError, OSError) as error:
        print(f"Cannot run: {error}")
        return 2
    if not examples:
        print("No examples in the sheet yet. See examples/STEWARD.md.")
        return 2
    verdicts = []
    for number, records in examples.items():
        verdict, found, checks = run_example(records)
        verdicts.append(verdict.split(":")[0])
        print(f"\nExample {number}: {records[0]['what_it_tries']}\n  {verdict}")
        for line in found:
            print(f"  - {line}")
        print("  Checks: " + "; ".join(
            f"{c['name']} {'PASS' if c['passed'] else 'FAIL'}" for c in checks))
    print("\n" + ", ".join(f"{v.lower()} {verdicts.count(v)}"
                           for v in ("AGREED", "CAUGHT", "MISSED", "FALSE ALARM")))
    return 0 if set(verdicts) == {"AGREED"} else 1


if __name__ == "__main__":
    sys.exit(main())
