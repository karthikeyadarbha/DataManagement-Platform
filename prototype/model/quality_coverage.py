"""What each attribute of each published table is expected to meet, and what tests it.

A drafted rule with a `quality:` block (dimension, optional severity, scope) is
turned into one expectation for each attribute its scope reaches. Each is then set
beside the checks that exist: a check on that attribute, or a program check that
implements the rule. A check on the whole table is listed but does not count as
testing an attribute. Used by the portal; the ontology builder shares the scope
rules and its own graph must agree with this (a test holds them together).
"""

import re
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
SIX = ["completeness", "accuracy", "timeliness", "consistency", "validity", "uniqueness"]
# A proposal, not a decision: the contract says "conformity", the procedure says validity.
DIMENSION_ALIASES = {"conformity": "validity"}
SCOPE_KEYS = {"fields", "cde", "cde_ids", "required", "suffix", "product"}


def field_facts(contract):
    """{table.attribute: {"table", "cdes", "required"}} in contract order."""
    found = {}
    for table in contract["schema"]:
        for field in table["properties"]:
            found[f"{table['name']}.{field['name']}"] = {
                "table": table["name"], "required": bool(field.get("required")),
                "cdes": [c["value"] for c in field.get("customProperties", [])
                         if c["property"] == "cdeId"]}
    return found


def resolve_scope(scope, facts):
    """The attributes a rule's quality scope reaches, in contract order."""
    out = []
    for name, info in facts.items():
        if "fields" in scope and name not in scope["fields"]:
            continue
        register = [c for c in info["cdes"] if c.startswith("CDE-")]
        if scope.get("cde") == "register" and not register:
            continue
        if scope.get("cde") == "any" and not info["cdes"]:
            continue
        if "cde_ids" in scope and not set(scope["cde_ids"]) & set(info["cdes"]):
            continue
        if scope.get("required") and not info["required"]:
            continue
        if "suffix" in scope and not any(name.endswith(x) for x in scope["suffix"]):
            continue
        out.append(name)
    return out


def program_checks(checks_path):
    """IDs of the rules checks.py can run, read without running it."""
    text = Path(checks_path).read_text(encoding="utf-8")
    return sorted(set(re.findall(r'^    "([A-Z0-9]+-\d+)": \(', text, re.M)))


def read_rules(rules_dir):
    """Every drafted rule that has a quality block, from both registers."""
    found = []
    for name in ("bcbs239.rules.yaml", "standards.rules.yaml"):
        text = (Path(rules_dir) / name).read_text(encoding="utf-8")
        found += [r for r in yaml.safe_load(text)["rules"] if r.get("quality")]
    return found


def contract_checks(contract):
    """([(attribute, dimension, check id)], [(table, dimension, check id)])."""
    on_field, on_table = [], []
    for table in contract["schema"]:
        on_table += [(table["name"], c["dimension"], c["id"]) for c in table.get("quality", [])]
        for field in table["properties"]:
            on_field += [(f"{table['name']}.{field['name']}", c["dimension"], c["id"])
                         for c in field.get("quality", [])]
    return on_field, on_table


def build(contract, rules, program, aliases=DIMENSION_ALIASES):
    """{"dimensions", "tables": [{"name", "rows"}], "product": [rule], "counts"}."""
    facts = field_facts(contract)
    fix = lambda d: aliases.get(d.lower(), d.lower())
    asked, product = {}, []
    for rule in rules:
        spec = rule["quality"]
        if spec["scope"].get("product"):
            product.append({"rule": rule["id"], "dimension": spec["dimension"],
                            "severity": spec.get("severity", ""),
                            "state": rule["today"]["state"]})
            continue
        for name in resolve_scope(spec["scope"], facts):
            cell = asked.setdefault((name, spec["dimension"]), {})
            cell[rule["id"]] = {"severity": spec.get("severity", ""),
                                "program": rule["id"] in program}
    on_field, on_table = contract_checks(contract)
    own, table_level = {}, {}
    for name, dim, check in on_field:
        own.setdefault((name, fix(dim)), []).append(check)
    for table, dim, check in on_table:
        table_level.setdefault((table, fix(dim)), []).append(check)
    tables, counts = [], {d: {"asked": 0, "tested": 0, "extra": 0} for d in SIX}
    for table in contract["schema"]:
        rows = []
        for field in table["properties"]:
            name = f"{table['name']}.{field['name']}"
            cells = {}
            for dim in SIX:
                rules = asked.get((name, dim), {})
                tests = list(own.get((name, dim), []))
                tests += [f"{r} (program)" for r, v in rules.items() if v["program"]]
                tests = sorted(set(tests))
                state = ("tested" if rules and tests else "asked" if rules
                         else "extra" if tests else "none")
                if rules:
                    counts[dim]["asked"] += 1
                if state == "tested":
                    counts[dim]["tested"] += 1
                if state == "extra":
                    counts[dim]["extra"] += 1
                cells[dim] = {"state": state,
                              "rules": {r: v["severity"] for r, v in sorted(rules.items())},
                              "tests": tests,
                              "table": sorted(table_level.get((table["name"], dim), []))}
            rows.append({"field": name, "attribute": field["name"], "cells": cells})
        tables.append({"name": table["name"], "rows": rows})
    return {"dimensions": SIX, "tables": tables, "product": product, "counts": counts}
