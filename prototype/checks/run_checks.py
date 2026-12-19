"""Run the checks for approved rules against the synthetic spike database.

  python run_checks.py                run the rules the portal shows as approved
  python run_checks.py --trial        also run unapproved ones; those do not count

Reads the spike database (read only), the source files of its load and the
portal. Stores each result in the portal. Needs prototype/spike/.env and
prototype/workflow/.env loaded (see README.md). Exit code 1 if a counted check
fails.
"""

import argparse
import csv
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for folder in ("model", "workflow", "spike"):
    sys.path.insert(0, str(HERE.parent / folder))

import db as spike
import review_items
import store
from checks import CHECKS, ID_COLUMNS, fingerprint


def basis(row, written_for):
    """Why a check does or does not count. row is the rule's row in the portal."""
    if row is None or row["approved"] is None:
        return "not approved"
    if fingerprint(row["approved"]) != written_for:
        return "approved in other wording"
    return "approved"


def plan(items, trial):
    """[(rule id, check, counts, skip reason)] from the portal's items."""
    steps = []
    for rule_id, (check, written_for, _, _) in CHECKS.items():
        why = basis(items.get(f"rule:{rule_id}"), written_for)
        if why == "approved in other wording":
            steps.append((rule_id, check, False,
                          "The approved wording differs from the one this check"
                          " was written for. Update the check."))
        elif why == "approved" or trial:
            steps.append((rule_id, check, why == "approved", None))
    return steps


def run(steps, inputs):
    results = []
    for rule_id, check, counts, skip in steps:
        outcome, detail = ("not run", skip) if skip else check(inputs)
        results.append({"rule_id": rule_id, "outcome": outcome, "counts": counts,
                        "detail": detail, "tests": CHECKS[rule_id][2],
                        "not_tested": CHECKS[rule_id][3]})
    return results


def record(portal, results):
    with portal.transaction():
        for result in results:
            portal.execute(
                "INSERT INTO check_results (rule_id, outcome, counts, detail,"
                " tests, not_tested) VALUES (%(rule_id)s, %(outcome)s,"
                " %(counts)s, %(detail)s, %(tests)s, %(not_tested)s)", result)


def read_sources(folder):
    """The source rows of the load, or None if a file is missing."""
    paths = {name: Path(folder) / f"{name}.csv" for name in ID_COLUMNS}
    if not all(p.exists() for p in paths.values()):
        return None
    sources = {}
    for name, path in paths.items():
        with path.open(encoding="utf-8", newline="") as handle:
            sources[name] = list(csv.DictReader(handle))
    return sources


def read_spike():
    with spike.connect() as conn:
        conn.read_only = True

        def rows(query):
            cursor = conn.execute(query)
            names = [column.name for column in cursor.description]
            return [dict(zip(names, row)) for row in cursor.fetchall()]

        tables = {}
        for row in rows("SELECT table_name, column_name FROM information_schema.columns"
                        " WHERE table_schema = 'public'"):
            tables.setdefault(row["table_name"], []).append(row["column_name"])

        def whole(table):
            return rows(f"SELECT * FROM {table}") if table in tables else []

        return {"tables": tables, "golden": whole("golden_client"),
                "crosswalk": whole("client_crosswalk"),
                "client_360": whole("client_360"),
                "matches": whole("match_decision")}


def read_inputs(portal, data_folder):
    return {
        **read_spike(),
        "sources": read_sources(data_folder),
        "contract": review_items.read(
            HERE.parent / "contract" / "customer.odcs.yaml"),
        "model": review_items.read(HERE.parent / "model" / "customer.model.yaml"),
        "terms": portal.execute("SELECT status, fields FROM terms").fetchall(),
    }


def report(results):
    if not results:
        return ("No rule with a check is approved, so nothing was run. Approve"
                " rules in the portal, or use --trial.")
    lines = []
    for r in results:
        label = "" if r["counts"] else "  (does not count)"
        lines.append(f"{r['rule_id']}  {r['outcome'].upper():<8}{label}\n"
                     f"         {r['detail']}")
    counted = [r for r in results if r["counts"]]
    lines.append(f"{len(results)} checks, {len(counted)} counted,"
                 f" {sum(r['outcome'] == 'fail' for r in counted)} counted failures.")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--trial", action="store_true",
                        help="also run rules that are not approved")
    parser.add_argument("--data", default="/tmp/spike-run",
                        help="folder with the source files of the load")
    args = parser.parse_args(argv)

    os.environ.setdefault("DB_PORT", "5434")  # the portal
    with store.connect() as portal:
        items = {row["id"]: row for row in store.items(portal)}
        results = run(plan(items, args.trial), read_inputs(portal, args.data))
        record(portal, results)
    print(report(results))
    return 1 if any(r["counts"] and r["outcome"] == "fail" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
