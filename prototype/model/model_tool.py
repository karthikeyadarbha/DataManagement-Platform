"""Check the information model and glossary, and compare the data contract.

Run with no arguments to check. Add --write to regenerate model.md and
glossary.md. Exit code 0 means the model and glossary are sound, the generated
pages are current and the contract agrees. Exit code 1 means at least one of
those is not true. Items to settle are listed but do not fail the check.
"""

import argparse
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
MODEL_PATH = HERE / "customer.model.yaml"
CONTRACT_PATH = HERE.parent / "contract" / "customer.odcs.yaml"
OUTPUT_PATH = HERE / "model.md"
GLOSSARY_PATH = HERE / "customer.glossary.yaml"
GLOSSARY_OUTPUT_PATH = HERE / "glossary.md"

IN_CONTRACT = {"yes", "no", "undecided"}
FIELD_STATES = {"documented", "confirm", "often_missing"}
TERM_STATUSES = {"proposed", "approved"}
RELATION_TYPES = {
    "identifies", "describes", "attribute_of", "held_under", "is_a",
    "borrowed_by", "measured_for",
}
# CDE-nnn: the division register (CPB-DG-ART-003). CUS-CDE-nn: critical to this
# product only; the numbers are those of document 03.
LOCAL_CDES = (4, 5, 7, 9, 13, 14, 16, 17, 18, 19, 20, 21, 22, 23, 24)
CDE_IDS = ({f"CDE-{number:03d}" for number in range(1, 26)}
           | {f"CUS-CDE-{number:02d}" for number in LOCAL_CDES})


def model_errors(model):
    """Problems inside the model itself."""
    errors = []
    names = [entity["name"] for entity in model["entities"]]
    for name in sorted(set(names)):
        if names.count(name) > 1:
            errors.append(f"entity {name} is defined twice")

    cdes = {}
    for entity in model["entities"]:
        name = entity["name"]
        fields = [attribute["name"] for attribute in entity["attributes"]]
        for field in sorted(set(fields)):
            if fields.count(field) > 1:
                errors.append(f"{name}.{field} is defined twice")
        for field in entity["key"]:
            if field not in fields:
                errors.append(f"{name}: key field {field} is not an attribute")
        if entity.get("in_contract") not in IN_CONTRACT:
            errors.append(f"{name}: in_contract must be yes, no or undecided")
        for attribute in entity["attributes"]:
            if "cde" in attribute:
                cdes.setdefault(attribute["cde"], []).append(
                    f"{name}.{attribute['name']}"
                )
    for cde, places in sorted(cdes.items()):
        if len(places) > 1:
            errors.append(f"{cde} is on more than one attribute: {', '.join(places)}")

    for relation in model["relationships"]:
        for end in ("from", "to"):
            if relation[end] not in names:
                errors.append(f"relationship refers to unknown entity {relation[end]}")

    for field, sources in model["source_fields"].items():
        for source, state in sources.items():
            if state not in FIELD_STATES:
                errors.append(f"source_fields.{field}.{source}: unknown state {state}")
    return errors


def _contract_key(table):
    keyed = [f for f in table["properties"] if f.get("primaryKey")]
    keyed.sort(key=lambda f: f.get("primaryKeyPosition", 1))
    return [f["name"] for f in keyed]


def _contract_cde(field):
    for entry in field.get("customProperties", []):
        if entry.get("property") == "cdeId":
            return entry.get("value")
    return None


def contract_differences(model, contract):
    """Where the contract's tables, fields, keys and CDE tags differ."""
    differences = []
    entities = {entity["name"]: entity for entity in model["entities"]}
    tables = {table["name"]: table for table in contract["schema"]}

    for name in sorted(set(tables) - set(entities)):
        differences.append(f"{name}: in the contract but not in the model")
    for name, entity in entities.items():
        table = tables.get(name)
        if table is None:
            if entity["in_contract"] == "yes":
                differences.append(f"{name}: missing from the contract")
            continue
        if entity["in_contract"] == "no":
            differences.append(f"{name}: internal in the model, but in the contract")
        wanted = {a["name"]: a for a in entity["attributes"]}
        found = {f["name"]: f for f in table["properties"]}
        for field in wanted:
            if field not in found:
                differences.append(f"{name}.{field}: missing from the contract")
        for field in found:
            if field not in wanted:
                differences.append(f"{name}.{field}: not in the model")
        for field in wanted:
            if field in found and wanted[field].get("cde") != _contract_cde(
                found[field]
            ):
                differences.append(f"{name}.{field}: critical element tag differs")
        if _contract_key(table) != entity["key"]:
            differences.append(
                f"{name}: key is {', '.join(_contract_key(table))}"
                f" but the model says {', '.join(entity['key'])}"
            )
    return differences


def render(model):
    """The model as a Markdown page with a Mermaid diagram."""
    lines = [
        "# Customer information model (generated)",
        "",
        "Generated from `customer.model.yaml` by `model_tool.py --write`. Do not edit.",
        "",
        f"Version {model['version']}, status: {model['status']}.",
        "",
        "```mermaid",
        "erDiagram",
    ]
    for relation in model["relationships"]:
        lines.append(
            f"    {relation['to']} ||--o{{ {relation['from']} :"
            f" \"{relation['label']}\""
        )
    for entity in model["entities"]:
        lines.append(f"    {entity['name']} {{")
        for attribute in entity["attributes"]:
            key = " PK" if attribute["name"] in entity["key"] else ""
            lines.append(f"        {attribute['type']} {attribute['name']}{key}")
        lines.append("    }")
    lines += [
        "```",
        "",
        "## Entities",
        "",
        "| Entity | One row per | Key | In contract |",
        "| --- | --- | --- | --- |",
    ]
    for entity in model["entities"]:
        lines.append(
            f"| `{entity['name']}` | {entity['description']} |"
            f" {', '.join(entity['key'])} | {entity['in_contract']} |"
        )
    lines += ["", "## Open questions", "", "| # | Question | Owner |",
              "| --- | --- | --- |"]
    for item in model["open_questions"]:
        lines.append(f"| {item['id']} | {item['question']} | {item['owner']} |")
    return "\n".join(lines) + "\n"


def glossary_errors(glossary, model):
    """Problems in the glossary, including elements that have no term."""
    errors = []
    terms = glossary["terms"]
    ids = [term["id"] for term in terms]
    for term_id in sorted(set(ids)):
        if ids.count(term_id) > 1:
            errors.append(f"term {term_id} is defined twice")

    fields = {
        f"{entity['name']}.{attribute['name']}"
        for entity in model["entities"]
        for attribute in entity["attributes"]
    }
    questions = {item["id"] for item in model["open_questions"]}
    cdes = {}
    for term in terms:
        term_id = term["id"]
        for key in ("name", "definition", "owner"):
            if not term.get(key):
                errors.append(f"{term_id}: no {key}")
        if term.get("status") not in TERM_STATUSES:
            errors.append(f"{term_id}: status must be proposed or approved")
        if term.get("status") == "approved" and not term.get("history"):
            errors.append(f"{term_id}: approved with no approval history")
        for field in term.get("fields", []):
            if field not in fields:
                errors.append(f"{term_id}: no model field {field}")
        for relation in term.get("related", []):
            if relation["type"] not in RELATION_TYPES:
                errors.append(f"{term_id}: unknown relation {relation['type']}")
            if relation["term"] not in ids:
                errors.append(f"{term_id}: unknown term {relation['term']}")
        if "open_question" in term and term["open_question"] not in questions:
            errors.append(f"{term_id}: unknown open question")
        if "cde" in term:
            cdes.setdefault(term["cde"], []).append(term_id)

    for cde in sorted(CDE_IDS):
        if cde not in cdes:
            errors.append(f"{cde} has no term")
        elif len(cdes[cde]) > 1:
            errors.append(f"{cde} has two terms: {', '.join(cdes[cde])}")
    for cde in sorted(set(cdes) - CDE_IDS):
        errors.append(f"{cde} is not in the critical data element register")
    return errors


def tags_to_settle(glossary, model):
    """Model fields tagged with an element whose term does not link to them."""
    term_of = {t["cde"]: t for t in glossary["terms"] if "cde" in t}
    items = []
    for entity in model["entities"]:
        for attribute in entity["attributes"]:
            term = term_of.get(attribute.get("cde"))
            field = f"{entity['name']}.{attribute['name']}"
            if term and field not in term.get("fields", []):
                items.append(
                    f"{field} is tagged {attribute['cde']}, but the term"
                    f" '{term['name']}' does not describe it"
                )
    return items


def render_glossary(glossary):
    lines = [
        "# Customer glossary (generated)",
        "",
        "Generated from `customer.glossary.yaml` by `model_tool.py --write`."
        " Do not edit.",
        "",
        "| Term | Definition | Owner (role) | Status | Element | Fields |"
        " Waits on question |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for term in glossary["terms"]:
        fields = ", ".join(f"`{f}`" for f in term.get("fields", []))
        lines.append(
            f"| {term['name']} | {term['definition']} | {term['owner']} |"
            f" {term['status']} | {term.get('cde', '')} |"
            f" {fields or 'no field'} | {term.get('open_question', '')} |"
        )
    names = {term["id"]: term["name"] for term in glossary["terms"]}
    lines += ["", "## How terms relate", ""]
    for term in glossary["terms"]:
        for relation in term.get("related", []):
            lines.append(
                f"- {term['name']} **{relation['type'].replace('_', ' ')}**"
                f" {names[relation['term']]}"
            )
    lines += ["", "Open questions are numbered as in [model.md](model.md)."]
    return "\n".join(lines) + "\n"


def _page(path, page, write):
    """Write or compare one generated page. Returns True if it is out of date."""
    if write:
        path.write_text(page, encoding="utf-8")
        print(f"{path.name}: written")
        return False
    stale = not path.exists() or path.read_text(encoding="utf-8") != page
    print(f"{path.name}: {'out of date, run with --write' if stale else 'up to date'}")
    return stale


def _load(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _report(title, items):
    print(title)
    for item in items:
        print(f"  - {item}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check the model and glossary.")
    parser.add_argument("--write", action="store_true", help="regenerate the pages")
    args = parser.parse_args(argv)

    model = _load(MODEL_PATH)
    errors = model_errors(model)
    if errors:
        _report(f"Model: {len(errors)} error(s)", errors)
        return 1
    print(f"Model: sound, {len(model['entities'])} entities")

    glossary = _load(GLOSSARY_PATH)
    errors = glossary_errors(glossary, model)
    if errors:
        _report(f"Glossary: {len(errors)} error(s)", errors)
        return 1
    print(f"Glossary: sound, {len(glossary['terms'])} terms")

    stale = _page(OUTPUT_PATH, render(model), args.write)
    stale |= _page(GLOSSARY_OUTPUT_PATH, render_glossary(glossary), args.write)

    differences = contract_differences(model, _load(CONTRACT_PATH))
    if differences:
        _report(f"Contract: {len(differences)} difference(s)", differences)
    else:
        print("Contract: agrees with the model")
    to_settle = tags_to_settle(glossary, model)
    if to_settle:
        _report(f"To settle: {len(to_settle)} item(s)", to_settle)
    return 1 if stale or differences else 0


if __name__ == "__main__":
    sys.exit(main())
