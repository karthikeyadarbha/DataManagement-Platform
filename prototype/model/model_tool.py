"""Check the information model, draw it, and compare the data contract with it.

Run with no arguments to check. Add --write to regenerate model.md.
Exit code 0 means the model is sound, model.md is current and the contract
agrees. Exit code 1 means at least one of those is not true.
"""

import argparse
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
MODEL_PATH = HERE / "customer.model.yaml"
CONTRACT_PATH = HERE.parent / "contract" / "customer.odcs.yaml"
OUTPUT_PATH = HERE / "model.md"

IN_CONTRACT = {"yes", "no", "undecided"}
FIELD_STATES = {"documented", "confirm", "often_missing"}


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


def _load(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _report(title, items):
    print(title)
    for item in items:
        print(f"  - {item}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check and draw the model.")
    parser.add_argument("--write", action="store_true", help="regenerate model.md")
    args = parser.parse_args(argv)

    model = _load(MODEL_PATH)
    errors = model_errors(model)
    if errors:
        _report(f"Model: {len(errors)} error(s)", errors)
        return 1
    print(f"Model: sound, {len(model['entities'])} entities")

    page = render(model)
    if args.write:
        OUTPUT_PATH.write_text(page, encoding="utf-8")
        print(f"Diagram: wrote {OUTPUT_PATH.name}")
        stale = False
    else:
        stale = (
            not OUTPUT_PATH.exists()
            or OUTPUT_PATH.read_text(encoding="utf-8") != page
        )
        print(
            "Diagram: out of date, run with --write"
            if stale
            else "Diagram: up to date"
        )

    differences = contract_differences(model, _load(CONTRACT_PATH))
    if differences:
        _report(f"Contract: {len(differences)} difference(s)", differences)
    else:
        print("Contract: agrees with the model")
    return 1 if stale or differences else 0


if __name__ == "__main__":
    sys.exit(main())
