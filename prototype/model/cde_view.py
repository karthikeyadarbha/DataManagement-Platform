"""Each critical data element on one page: its definition, where it is held, where it goes,
and how its quality is tested.

This holds no data of its own. It sets side by side what the portal already keeps (the
glossary term, the approved mappings, the flows, the drafted quality rules and the latest
check results), so a business owner finds all of it in one place. Nothing here decides
anything: every state is the state of the record it came from.
"""


def build(terms, gap, lineage, coverage, results, rule_states, incidents, facts):
    """One entry for each critical data element in the division register.

    terms: glossary rows. gap: gap_report.build(). lineage: lineage.build().
    coverage: quality_coverage.build(). results: {rule ID: latest check result}.
    rule_states: {rule ID: review state}. incidents: dq_incidents rows.
    facts: quality_coverage.field_facts(contract), which says which field holds which element.
    """
    held = {e["id"]: e for e in gap["elements"]}
    on_field = {f["field"]: f for f in lineage["fields"]}
    cells = {row["field"]: row["cells"]
             for table in coverage["tables"] for row in table["rows"]}
    entries = []
    for term in sorted((t for t in terms if (t["cde"] or "").startswith("CDE-")),
                       key=lambda t: t["cde"]):
        cde = term["cde"]
        fields = [name for name, info in facts.items() if cde in info["cdes"]]
        sources = held.get(cde, {"approved": [], "waiting": [], "finding": ""})
        feeds = [{"field": name, "feeds": on_field[name]["sources"]}
                 for name in fields if name in on_field]
        expectations = _expectations(fields, cells, results, rule_states)
        entry = {
            "id": cde, "name": term["name"], "definition": term["definition"],
            "owner": term["owner"], "term_id": term["id"],
            "term_status": term["status"],
            "change_pending": bool(term.get("open_proposal")),
            "fields": fields, "sources": sources, "lineage": feeds,
            "expectations": expectations,
            "incidents": [i for i in incidents
                          if i["state"] == "open" and i["attribute"] in fields],
        }
        entry["chips"] = _chips(entry)
        entries.append(entry)
    return entries


def _expectations(fields, cells, results, rule_states):
    found = []
    for name in fields:
        for dimension, cell in cells.get(name, {}).items():
            if cell["state"] == "none":
                continue
            found.append({
                "field": name, "dimension": dimension, "state": cell["state"],
                "rules": [{"id": rule, "severity": severity,
                           "review": rule_states.get(rule), "result": results.get(rule)}
                          for rule, severity in cell["rules"].items()],
                "tests": cell["tests"], "table": cell["table"]})
    return found


def _chips(entry):
    """Four short states a business owner can read at a glance."""
    sources = entry["sources"]
    if sources["approved"]:
        source = ("approved", "Source approved")
    elif sources["waiting"]:
        source = ("drafted", "Source drafted")
    else:
        source = ("none", "No source found yet")

    if not entry["fields"]:
        lineage = ("none", "Not in the published data")
    else:
        feeds = [entry_["feeds"] for entry_ in entry["lineage"]]
        every = [[f["state"] for f in group] for group in feeds]
        if every and all(states and all(s == "approved" for s in states) for states in every):
            lineage = ("approved", "Lineage approved")
        elif any(every):
            lineage = ("drafted", "Lineage declared")
        else:
            lineage = ("none", "No feed declared")

    asked = [e for e in entry["expectations"] if e["state"] in ("tested", "asked")]
    tested = [e for e in asked if e["state"] == "tested"]
    if not asked:
        quality = ("none", "No quality expectation")
    elif len(tested) == len(asked):
        quality = ("approved", f"Quality: {len(tested)} of {len(asked)} tested")
    elif tested:
        quality = ("drafted", f"Quality: {len(tested)} of {len(asked)} tested")
    else:
        quality = ("none", f"Quality: 0 of {len(asked)} tested")

    definition = (("approved", "Definition approved") if entry["term_status"] == "approved"
                  else ("drafted", "Definition proposed"))
    return {"definition": definition, "source": source,
            "lineage": lineage, "quality": quality, "outcomes": _outcomes(entry)}


def _outcomes(entry):
    """Latest check outcome of each rule that tests this element, counted once."""
    seen = {}
    for expectation in entry["expectations"]:
        for rule in expectation["rules"]:
            if rule["result"] is not None:
                seen[rule["id"]] = rule["result"]
    counted = [r for r in seen.values() if r["counts"]]
    return {"pass": sum(r["outcome"] == "pass" for r in seen.values()),
            "fail": sum(r["outcome"] == "fail" for r in seen.values()),
            "not run": sum(r["outcome"] == "not run" for r in seen.values()),
            "counted": len(counted), "total": len(seen)}
