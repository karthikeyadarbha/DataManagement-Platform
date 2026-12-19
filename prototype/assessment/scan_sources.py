"""Scan the extracts listed in the source register and store what they hold.

  python scan_sources.py [--data FOLDER]

Stores names and counts only: never a value or a row from a source, not even in
an error message. Needs prototype/workflow/.env loaded (see README.md).
"""

import argparse
import csv
import os
import re
import sys
from datetime import date
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
REGISTER = HERE / "sources.yaml"
KEYS = ("id", "name", "type", "owner", "leaves_by", "frequency", "file")
TYPES = ("application", "legacy", "data lake", "data asset")
# A file with no header row would otherwise have its first record stored as
# column names, so anything that does not look like a column name is refused.
COLUMN_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,62}")


class Unreadable(Exception):
    """The extract cannot be scanned. The message holds no source value."""


def read_register(path=REGISTER):
    sources = yaml.safe_load(Path(path).read_text(encoding="utf-8"))["sources"]
    seen = set()
    for source in sources:
        missing = [k for k in KEYS if not source.get(k)]
        if missing:
            raise ValueError(f"{source.get('id', '?')}: no {', '.join(missing)}")
        if source["type"] not in TYPES:
            raise ValueError(f"{source['id']}: unknown type {source['type']}")
        if source["id"] in seen:
            raise ValueError(f"{source['id']}: listed twice")
        seen.add(source["id"])
    return sources


def _is_date(value):
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def kind(values):
    """The narrowest type that every filled value fits."""
    if not values:
        return "empty"
    if all(re.fullmatch(r"-?(0|[1-9]\d*)", v) for v in values):
        return "integer"
    if all(re.fullmatch(r"-?\d+\.\d+", v) for v in values):
        return "decimal"
    if all(_is_date(v) for v in values):
        return "date"
    return "text"


def profile(name, values):
    filled = [v.strip() for v in values if v.strip()]
    counts = {}
    for value in filled:
        counts[value] = counts.get(value, 0) + 1
    return {
        "name": name, "type": kind(filled), "blank": len(values) - len(filled),
        "distinct": len(counts),
        # rows whose value also appears on another row
        "repeated": sum(n for n in counts.values() if n > 1),
    }


def scan_file(path):
    """(row count, [column profiles]) of a CSV extract with a header row."""
    try:
        with Path(path).open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.reader(handle, strict=True))
    except FileNotFoundError:
        raise Unreadable("The file was not found.") from None
    except (OSError, UnicodeError, csv.Error):
        raise Unreadable("The file could not be read as UTF-8 CSV.") from None
    if not rows:
        raise Unreadable("The file is empty.")
    header, records = rows[0], [r for r in rows[1:] if r]
    if not all(COLUMN_NAME.fullmatch(name) for name in header):
        raise Unreadable("The first row does not look like column names.")
    if len(set(header)) != len(header):
        raise Unreadable("Two columns have the same name.")
    if any(len(record) != len(header) for record in records):
        raise Unreadable("Some rows have more or fewer values than the header.")
    return len(records), [profile(name, [r[i] for r in records])
                          for i, name in enumerate(header)]


def scan(sources, folder):
    """One result for each registered source, scanned or not."""
    results = []
    for source in sources:
        result = {k: source[k] for k in KEYS if k not in ("id", "file")}
        result.update(source_id=source["id"], row_count=None, columns=[],
                      problem=None)
        try:
            result["row_count"], result["columns"] = scan_file(
                Path(folder) / source["file"])
        except Unreadable as unreadable:
            result["problem"] = str(unreadable)
        results.append(result)
    return results


def record(portal, results):
    from psycopg.types.json import Jsonb
    with portal.transaction():
        for result in results:
            portal.execute(
                "INSERT INTO source_scans (source_id, name, type, owner,"
                " leaves_by, frequency, row_count, columns, problem) VALUES"
                " (%(source_id)s, %(name)s, %(type)s, %(owner)s, %(leaves_by)s,"
                " %(frequency)s, %(row_count)s, %(columns)s, %(problem)s)",
                {**result, "columns": Jsonb(result["columns"])})


def report(results):
    lines = []
    for r in results:
        if r["problem"]:
            lines.append(f"{r['source_id']:<11}NOT SCANNED  {r['problem']}")
            continue
        blank = [f"{c['name']} {c['blank']}" for c in r["columns"] if c["blank"]]
        lines.append(f"{r['source_id']:<11}{r['row_count']} rows,"
                     f" {len(r['columns'])} columns; blanks:"
                     f" {', '.join(blank) or 'none'}")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", default="/tmp/spike-run",
                        help="folder with the extracts")
    args = parser.parse_args(argv)

    sys.path.insert(0, str(HERE.parent / "workflow"))
    import store

    os.environ.setdefault("DB_PORT", "5434")  # the portal
    results = scan(read_register(), args.data)
    with store.connect() as portal:
        record(portal, results)
    print(report(results))
    return 1 if any(r["problem"] for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
