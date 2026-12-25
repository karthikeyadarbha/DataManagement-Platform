"""Which systems hold each critical data element, from the approved mappings.

The portal and the governance assistant both use this, so they give the same
answer. Only an approved mapping counts. "No source" is said only once every
column of every registered system has been reviewed; until then the element has
no approved source *yet*.
"""


def build(elements, mappings, scan):
    """elements: [{id, name, owner}]. mappings: [{source_id, column, element,
    approved_element, state}]. scan: the latest scan, one row for each source.
    """
    by_column = {(m["source_id"], m["column"]): m for m in mappings}
    found = {e["id"]: {**e, "approved": [], "waiting": []} for e in elements}
    columns = reviewed = 0
    for source in scan:
        for column in source["columns"]:
            columns += 1
            mapping = by_column.get((source["source_id"], column["name"]))
            if mapping is None:
                continue
            holding = {"system": source["name"], "source_id": source["source_id"],
                       "column": column["name"],
                       "rows": source["row_count"], "blank": column["blank"],
                       "state": mapping["state"]}
            approved = mapping["approved_element"]
            if approved is not None:
                reviewed += 1
                if approved in found:
                    found[approved]["approved"].append(holding)
            # a draft or a change that nobody has approved yet
            if (mapping["state"] in ("drafted", "submitted")
                    and mapping["element"] != approved
                    and mapping["element"] in found):
                found[mapping["element"]]["waiting"].append(holding)
    report = {
        "columns": columns, "reviewed": reviewed,
        "not_scanned": [s["name"] for s in scan if s["problem"]],
        "elements": [found[key] for key in sorted(found)],
    }
    for entry in report["elements"]:
        entry["systems"] = len({h["system"] for h in entry["approved"]})
        entry["finding"] = _finding(entry, report)
    return report


def _finding(entry, report):
    gaps = []
    open_columns = report["columns"] - report["reviewed"]
    if open_columns:
        gaps.append(f"{open_columns} of {report['columns']} columns are not reviewed")
    if report["not_scanned"]:
        gaps.append(f"not scanned: {', '.join(report['not_scanned'])}")
    unfinished = "; ".join(gaps)
    if not report["columns"]:
        return "nothing has been scanned"
    if entry["systems"] == 0:
        return (f"no approved source yet ({unfinished}, so one may still be found)"
                if unfinished else
                "no source: every column has been reviewed and none holds it")
    text = ("one approved source" if entry["systems"] == 1 else
            f"approved sources in {entry['systems']} systems; its owner decides"
            " which is the source of record")
    return f"{text} ({unfinished})" if unfinished else text
