"""Which system feeds which, joined to the business terms.

The flows are declared by hand in the source register. This adds what the
platform already knows: the glossary term on each published field, the mapping
of each source column, and whether the last scan saw the column.
"""

from pathlib import Path

import yaml

USES = ("copied", "matched", "calculated")
FEED_KEYS = ("from", "to", "how", "frequency", "evidence", "basis", "columns")


def read(register_path, contract_path):
    """(systems, feeds, published fields). Refuses a register that does not add up."""
    register = yaml.safe_load(Path(register_path).read_text(encoding="utf-8"))
    contract = yaml.safe_load(Path(contract_path).read_text(encoding="utf-8"))
    fields = [f"{table['name']}.{column['name']}"
              for table in contract["schema"] for column in table["properties"]]
    systems = register["sources"] + register.get("other_systems", [])
    ids = [s["id"] for s in systems]
    if len(set(ids)) != len(ids):
        raise ValueError("A system is listed twice.")
    feeds = register.get("feeds", [])
    for feed in feeds:
        name = f"feed {feed.get('from', '?')} to {feed.get('to', '?')}"
        missing = [k for k in FEED_KEYS if not feed.get(k)]
        if missing:
            raise ValueError(f"{name}: no {', '.join(missing)}")
        if feed["from"] not in ids or feed["to"] not in ids:
            raise ValueError(f"{name}: unknown system")
        if feed["evidence"] != "declared":
            raise ValueError(f"{name}: only 'declared' can be recorded by hand")
        for column in feed["columns"]:
            if not column.get("column") or column.get("use") not in USES:
                raise ValueError(f"{name}: a column needs a name and a use")
            if column.get("into") not in fields:
                raise ValueError(
                    f"{name}: {column.get('into')} is not in the contract")
    return systems, feeds, fields


def build(systems, feeds, fields, scan, mappings, terms):
    """scan: the latest scan. mappings: {(source ID, column): mapping item}.
    terms: glossary rows with name, definition, owner, status, cde and fields.
    """
    names = {s["id"]: s["name"] for s in systems}
    scanned = {s["source_id"]: {c["name"] for c in s["columns"]}
               for s in scan if not s["problem"]}
    on_field = {f: [t for t in terms if f in (t.get("fields") or [])]
                for f in fields}
    sources = {f: [] for f in fields}
    carried = set()
    for feed in feeds:
        for column in feed["columns"]:
            key = (feed["from"], column["column"])
            carried.add(key)
            entry = {
                "system": names[feed["from"]], "system_id": feed["from"],
                "column": column["column"], "use": column["use"],
                "rule": column.get("rule"), "evidence": feed["evidence"],
                "mapping": _mapping(mappings.get(key)),
                # None: that system has not been scanned, so nothing to check
                "in_scan": (column["column"] in scanned[feed["from"]]
                            if feed["from"] in scanned else None),
            }
            entry["conflict"] = _conflict(entry, on_field[column["into"]])
            sources[column["into"]].append(entry)
    return {
        "flows": [{**feed, "from_name": names[feed["from"]],
                   "to_name": names[feed["to"]]} for feed in feeds],
        "fields": [{"field": f, "table": f.split(".")[0], "terms": on_field[f],
                    "sources": sources[f]} for f in fields],
        "not_carried": [
            {"system": s["name"], "column": c["name"],
             "mapping": _mapping(mappings.get((s["source_id"], c["name"])))}
            for s in scan for c in s["columns"]
            if (s["source_id"], c["name"]) not in carried],
    }


def _mapping(item):
    """The element a source column holds: approved if there is one, else drafted."""
    if item is None:
        return None
    if item["approved_element"] is not None:
        return {"element": item["approved_element"], "state": "approved"}
    return {"element": item["element"], "state": item["state"]}


def _conflict(entry, terms):
    """A copied column should hold the same element as the field it lands in."""
    mapping = entry["mapping"]
    expected = sorted({t["cde"] for t in terms if t.get("cde")})
    if (entry["use"] != "copied" or not mapping or mapping["element"] == "none"
            or not expected or mapping["element"] in expected):
        return None
    return (f"the column is mapped to {mapping['element']}, but the field's term"
            f" is {', '.join(expected)}")
