"""Which system feeds which, joined to the business terms.

The flows are declared by hand, in the source register or by a steward in the
portal, then reviewed there: a steward checks each one and the sending system's
owner approves it. This adds what the platform already knows: the glossary term on each published
field, the mapping of each source column, and whether the last scan saw it.
"""

import re
from pathlib import Path

import yaml

USES = ("copied", "matched", "calculated")
FEED_KEYS = ("from", "to", "how", "frequency", "evidence", "basis", "columns")
COLUMN_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,62}")
# A field in a system that the contract does not describe: name or table.name.
FIELD_NAME = re.compile(rf"{COLUMN_NAME.pattern}(\.{COLUMN_NAME.pattern})?")
PREFIX = "flow:"
# How far a flow has got. "Confirmed" is left for evidence from the data.
REVIEW = {"not sent": "declared, not sent for review",
          "drafted": "declared, not checked",
          "submitted": "declared, waiting for the owner",
          "approved": "owner approved",
          "rejected": "rejected"}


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
    pairs = [(f.get("from"), f.get("to")) for f in feeds]
    if len(set(pairs)) != len(pairs):
        raise ValueError("Two feeds join the same two systems.")
    for feed in feeds:
        name = f"feed {feed.get('from', '?')} to {feed.get('to', '?')}"
        missing = [k for k in FEED_KEYS if not feed.get(k)]
        if missing:
            raise ValueError(f"{name}: no {', '.join(missing)}")
        if feed["from"] not in ids or feed["to"] not in ids:
            raise ValueError(f"{name}: unknown system")
        if feed["evidence"] != "declared":
            raise ValueError(f"{name}: only 'declared' can be recorded by hand")
        try:
            check_columns(feed["columns"],
                          fields if feed["to"] in holders(systems) else None)
        except ValueError as problem:
            raise ValueError(f"{name}: {problem}") from None
    return systems, feeds, fields


def holders(systems):
    """The systems whose fields the published contract lists."""
    return {s["id"] for s in systems if s.get("publishes") == "contract"}


def check_columns(columns, fields, scanned=None):
    """Refuse a line that does not add up.

    fields: the contract's fields, or None if the receiving system is not the one
    the contract describes. scanned: the source's column names.
    """
    if not columns:
        raise ValueError("a flow carries at least one column")
    seen = set()
    for line in columns:
        column, into = line.get("column"), line.get("into")
        if not column or not COLUMN_NAME.fullmatch(column):
            raise ValueError("each line needs a column name")
        if line.get("use") not in USES:
            raise ValueError(f"{column}: use is one of {', '.join(USES)}")
        if fields is None:
            if not into or not FIELD_NAME.fullmatch(into):
                raise ValueError(f"{column}: say which field it goes into,"
                                 " as name or table.name")
        elif into not in fields:
            raise ValueError(f"{into} is not in the contract")
        if scanned is not None and column not in scanned:
            raise ValueError(f"{column} was not found in the last scan")
        if (column, into) in seen:
            raise ValueError(f"{column} into {into} is listed twice")
        seen.add((column, into))


def flow_id(source, target):
    return f"{PREFIX}{source}.{target}"


def flow(from_id, to_id, names, how, frequency, columns):
    """One flow in the shape that is reviewed and stored."""
    return {
        "from": from_id, "to": to_id,
        "from_name": names[from_id], "to_name": names[to_id],
        "how": how, "frequency": frequency,
        "columns": [{k: c[k] for k in ("column", "into", "use", "rule") if c.get(k)}
                    for c in columns],
    }


def system_id(name):
    """The ID of a system a steward named. No dots: flow IDs join two with one."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def known_systems(systems, items=()):
    """{ID: name and owner role}: the register's, and any a steward has added.

    A system added in the portal has an owner role only once it has sent data.
    """
    known = {s["id"]: {"name": s["name"], "owner": s["owner"]} for s in systems}
    for item in items:
        if item["state"] == "rejected":
            continue
        found = item["flow"]
        for end in ("from", "to"):
            entry = known.setdefault(
                found[end], {"name": found[f"{end}_name"], "owner": None})
            if end == "from" and entry["owner"] is None:
                entry["owner"] = item["owner"]
    return known


def wording(found):
    """Every part of a flow as text, so that approval covers each of them."""
    lines = [f"The {found['from_name']} sends data to the {found['to_name']}"
             f" by {found['how']}, {found['frequency']}."]
    for line in found["columns"]:
        rule = f", {line['rule']}" if line.get("rule") else ""
        lines.append(f"{line['column']} into {line['into']}: {line['use']}{rule}")
    return "\n".join(lines)


def drafts(systems, feeds):
    """The register's flows as items for the portal to review."""
    names = {s["id"]: s["name"] for s in systems}
    owners = {s["id"]: s["owner"] for s in systems}
    result = []
    for feed in feeds:
        found = flow(feed["from"], feed["to"], names, feed["how"],
                     feed["frequency"], feed["columns"])
        result.append({
            "id": flow_id(feed["from"], feed["to"]), "kind": "flow",
            "title": f"Flow: {found['from_name']} to {found['to_name']}",
            "statement": wording(found), "flow": found,
            "evidence": [("Source", "The feeds list in the source register"),
                         ("Basis", feed["basis"]),
                         ("Evidence", "Declared: someone says so. Nothing has"
                                      " been observed in the data.")],
            "owner": owners[feed["from"]],
            "owner_basis": "Owns the sending system.",
            "first_batch": False, "open_question": None,
        })
    return result


def _reviewed(systems, feeds, items):
    """Each flow as it should be shown: the approved version if there is one."""
    names = {s["id"]: s["name"] for s in systems}
    by_pair = {tuple(i["id"][len(PREFIX):].split(".", 1)): i for i in items}
    flows = []
    for feed in feeds:
        item = by_pair.pop((feed["from"], feed["to"]), None)
        shown = {**flow(feed["from"], feed["to"], names, feed["how"],
                        feed["frequency"], feed["columns"]),
                 "basis": feed["basis"], "evidence": feed["evidence"],
                 "item": None, "state": "not sent", "pending": False,
                 "in_register": True}
        if item is not None:
            _apply(shown, item)
        flows.append(shown)
    for item in by_pair.values():
        # A flow added in the portal carries its own basis and is shown whatever
        # its state. One that has left the register is shown only if approved:
        # an approval stands even after its line has gone.
        added = "basis" in (item["approved_flow"] or item["flow"])
        if not added and item["approved_flow"] is None:
            continue
        shown = {"basis": "No longer in the source register.",
                 "evidence": "declared", "pending": False, "in_register": False}
        _apply(shown, item)
        flows.append(shown)
    return flows


def _apply(shown, item):
    approved = item["approved_flow"]
    shown.update(approved if approved is not None else item["flow"])
    shown.update(item=item["id"],
                 state="approved" if approved is not None else item["state"],
                 # a change to an approved flow that nobody has approved yet
                 pending=(approved is not None
                          and item["state"] in ("drafted", "submitted")))


def build(systems, feeds, fields, scan, mappings, terms, items=()):
    """scan: the latest scan. mappings: {(source ID, column): mapping item}.
    terms: glossary rows with name, definition, owner, status, cde and fields.
    items: the flow items in the portal, with state, flow and approved_flow.
    """
    scanned = {s["source_id"]: {c["name"] for c in s["columns"]}
               for s in scan if not s["problem"]}
    on_field = {f: [t for t in terms if f in (t.get("fields") or [])]
                for f in fields}
    sources = {f: [] for f in fields}
    carried = set()
    flows = _reviewed(systems, feeds, items)
    publishers = holders(systems)
    for shown in flows:
        shown["review"] = REVIEW[shown["state"]]
        shown["to_contract"] = shown["to"] in publishers
        if shown["state"] == "rejected":
            continue  # listed as a flow, but it feeds nothing
        for column in shown["columns"]:
            key = (shown["from"], column["column"])
            carried.add(key)
            entry = {
                "system": shown["from_name"], "system_id": shown["from"],
                "column": column["column"], "use": column["use"],
                "rule": column.get("rule"), "state": shown["state"],
                "review": shown["review"], "flow_item": shown.get("item"),
                "mapping": _mapping(mappings.get(key)),
                # None: that system has not been scanned, so nothing to check
                "in_scan": (column["column"] in scanned[shown["from"]]
                            if shown["from"] in scanned else None),
            }
            # another system's field, or one that has since left the contract
            if not shown["to_contract"] or column["into"] not in sources:
                continue
            entry["conflict"] = _conflict(entry, on_field[column["into"]])
            sources[column["into"]].append(entry)
    return {
        "flows": flows,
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
