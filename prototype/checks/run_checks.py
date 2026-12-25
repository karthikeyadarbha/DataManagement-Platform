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
import quality_coverage
import review_items
import store
from checks import CHECKS, ID_COLUMNS, fingerprint, rises
from psycopg import sql

RULES = HERE.parent / "rules"
# Rules whose scope comes from the rule register's quality block (see quality_coverage).
SCOPED = ("ART-01", "SOP-21")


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


def record(portal, results, measures=(), incidents=()):
    """Results, null counts and any incidents, in one transaction: all or nothing."""
    with portal.transaction():
        for result in results:
            portal.execute(
                "INSERT INTO check_results (rule_id, outcome, counts, detail,"
                " tests, not_tested) VALUES (%(rule_id)s, %(outcome)s,"
                " %(counts)s, %(detail)s, %(tests)s, %(not_tested)s)", result)
        for attribute, rows, nulls in measures:
            portal.execute(
                "INSERT INTO quality_measures (attribute, rows_total, nulls)"
                " VALUES (%s, %s, %s)", (attribute, rows, nulls))
        opened = []
        for rule_id, attribute, severity, detail in incidents:
            # the database allows one open incident per rule and attribute
            row = portal.execute(
                "INSERT INTO dq_incidents (rule_id, attribute, severity, detail)"
                " VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING RETURNING id",
                (rule_id, attribute, severity, detail)).fetchone()
            if row:
                opened.append((row["id"], attribute))
    return opened


def incidents_to_open(results, inputs):
    """A P1 incident for each attribute that breached SOP-21, if the rule counts."""
    result = next((r for r in results if r["rule_id"] == "SOP-21"), None)
    if not result or not result["counts"] or result["outcome"] != "fail":
        return []
    return [("SOP-21", attribute, inputs["severity"]["SOP-21"],
             f"Null rate {float(old * 100):.1f}% to {float(new * 100):.1f}%"
             f" (+{float(rise):.1f} points).")
            for attribute, old, new, rise in rises(inputs)]


def scope_and_severity(contract):
    """{rule: [attributes]} and {rule: severity}, from the rule register's quality blocks."""
    facts = quality_coverage.field_facts(contract)
    rules = {r["id"]: r for r in quality_coverage.read_rules(RULES) if r["id"] in SCOPED}
    scope = {rid: quality_coverage.resolve_scope(r["quality"]["scope"], facts)
             for rid, r in rules.items()}
    severity = {rid: r["quality"].get("severity", "") for rid, r in rules.items()}
    return scope, severity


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


def null_counts(conn, tables, attributes):
    """{table.column: (rows, nulls)}, or None where the table or column is missing.

    Counted in the database. Only the two totals come back, never a value.
    """
    found = {}
    for attribute in attributes:
        table, column = attribute.split(".", 1)
        if column not in tables.get(table, []):
            found[attribute] = None
            continue
        row = conn.execute(sql.SQL("SELECT count(*), count(*) FILTER (WHERE {c} IS NULL)"
                                   " FROM {t}").format(c=sql.Identifier(column),
                                                       t=sql.Identifier(table))).fetchone()
        found[attribute] = (row[0], row[1])
    return found


def read_spike(attributes=()):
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
                # B239-14 is about manual matches: the rule engine's own decisions are not
                "matches": (rows("SELECT * FROM match_decision WHERE decision IN"
                                 " ('steward_match', 'steward_reject')")
                            if "match_decision" in tables else []),
                "null_counts": null_counts(conn, tables, attributes)}


def previous_measures(portal):
    """{attribute: (rows, nulls)} from the last recorded run."""
    return {row["attribute"]: (row["rows_total"], row["nulls"]) for row in portal.execute(
        "SELECT DISTINCT ON (attribute) attribute, rows_total, nulls FROM quality_measures"
        " ORDER BY attribute, id DESC").fetchall()}


def read_inputs(portal, data_folder):
    contract = review_items.read(HERE.parent / "contract" / "customer.odcs.yaml")
    scope, severity = scope_and_severity(contract)
    attributes = sorted({a for names in scope.values() for a in names})
    return {
        **read_spike(attributes),
        "sources": read_sources(data_folder),
        "contract": contract,
        "model": review_items.read(HERE.parent / "model" / "customer.model.yaml"),
        "terms": portal.execute("SELECT status, fields FROM terms").fetchall(),
        "scope": scope, "severity": severity,
        "previous": previous_measures(portal),
    }


def report(results, opened=()):
    if not results:
        return ("No rule with a check is approved, so nothing was run. Approve"
                " rules in the portal, or use --trial.")
    lines = []
    for r in results:
        label = "" if r["counts"] else "  (does not count)"
        lines.append(f"{r['rule_id']}  {r['outcome'].upper():<8}{label}\n"
                     f"         {r['detail']}")
    for number, attribute in opened:
        lines.append(f"Opened P1 incident {number} for {attribute}.")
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
        inputs = read_inputs(portal, args.data)
        results = run(plan(items, args.trial), inputs)
        ran = {r["rule_id"] for r in results}
        measures = [(a, *inputs["null_counts"][a]) for a in inputs["scope"].get("SOP-21", [])
                    if "SOP-21" in ran and inputs["null_counts"].get(a)]
        opened = record(portal, results, measures, incidents_to_open(results, inputs))
    print(report(results, opened))
    return 1 if any(r["counts"] and r["outcome"] == "fail" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
