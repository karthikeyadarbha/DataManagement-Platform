"""Check a data contract against ODCS 3.2.0 and the platform's own rules.

Errors make the contract invalid (exit code 1). Items that only block
certification, such as an unnamed owner, are listed but do not fail the run.
"""

import argparse
import json
import re
import sys
from pathlib import Path

import yaml
from jsonschema.validators import validator_for

HERE = Path(__file__).resolve().parent
SCHEMA_PATH = HERE / "schema" / "odcs-json-schema-v3.2.0.json"
DEFAULT_CONTRACT = HERE / "customer.odcs.yaml"

API_VERSION = "v3.2.0"
CLASSIFICATIONS = {"PUBLIC", "INTERNAL", "CONFIDENTIAL-COMM",
                   "RESTRICTED-PRIVATE-VIP", "MNPI-WALLED"}
# CDE-nnn: the division register (CPB-DG-ART-003). CUS-CDE-nn: critical to this
# product only; the numbers are those of document 03.
LOCAL_CDES = (4, 5, 7, 9, 13, 14, 16, 17, 18, 19, 20, 21, 22, 23, 24)
CDE_IDS = ({f"CDE-{number:03d}" for number in range(1, 26)}
           | {f"CUS-CDE-{number:02d}" for number in LOCAL_CDES})
# Classification the register gives each of its elements; CONFIDENTIAL-COMM if not listed.
REGISTER_CLASS = {f"CDE-{number:03d}": level for level, numbers in (
    ("INTERNAL", (1, 8, 11, 19, 25)),
    ("RESTRICTED-PRIVATE-VIP", (6, 9, 10, 21)),
    ("MNPI-WALLED", (17, 23)),
) for number in numbers}
RULE_ID = re.compile(r"^CUS-[A-Z]{3}-\d{2}$")
# A rule entry names a rule and nothing more: its text and thresholds are not here.
RULE_KEYS = {"id", "type", "engine", "implementation", "dimension"}


def schema_errors(contract, schema):
    validator = validator_for(schema)(schema)
    return [
        f"ODCS schema: {'/'.join(map(str, error.absolute_path)) or '(top)'}:"
        f" {error.message[:200]}"
        for error in validator.iter_errors(contract)
    ]


def _custom(item, name):
    for entry in item.get("customProperties", []):
        if entry.get("property") == name:
            return entry.get("value")
    return None


def _owner(contract):
    for member in contract.get("team", {}).get("members", []):
        if member.get("role") == "owner":
            return member
    return None


def _rules(contract):
    """Yield (place, rule) for every quality entry."""
    for table in contract.get("schema", []):
        for rule in table.get("quality", []):
            yield table["name"], rule
        for field in table.get("properties", []):
            for rule in field.get("quality", []):
                yield f"{table['name']}.{field['name']}", rule


def platform_errors(contract):
    """Rules on top of ODCS. Expects a contract that passed the schema."""
    errors = []
    if contract["apiVersion"] != API_VERSION:
        errors.append(f"apiVersion must be {API_VERSION}")
    if _owner(contract) is None:
        errors.append("no team member has the role 'owner'")
    if not any(
        sla.get("property") == "timeOfAvailability"
        for sla in contract.get("slaProperties", [])
    ):
        errors.append("no freshness promise (slaProperties timeOfAvailability)")

    cde_places = {}
    if not contract.get("schema"):
        errors.append("the contract lists no tables")
    for table in contract.get("schema", []):
        if not table.get("description"):
            errors.append(f"{table['name']}: no description")
        if not table.get("properties"):
            errors.append(f"{table['name']}: no fields")
        for field in table.get("properties", []):
            place = f"{table['name']}.{field['name']}"
            for key in ("description", "logicalType", "physicalType"):
                if not field.get(key):
                    errors.append(f"{place}: no {key}")
            if field.get("classification") not in CLASSIFICATIONS:
                errors.append(f"{place}: no valid sensitivity classification")
            cde = _custom(field, "cdeId")
            if cde:
                cde_places.setdefault(cde, []).append(place)
                if cde in CDE_IDS and cde.startswith("CDE-"):
                    wanted = REGISTER_CLASS.get(cde, "CONFIDENTIAL-COMM")
                    if field.get("classification") != wanted:
                        errors.append(f"{place}: the register classifies {cde} {wanted}")

    seen = set()
    for place, rule in _rules(contract):
        rule_id = rule.get("id", "")
        if not RULE_ID.match(rule_id):
            errors.append(f"{place}: quality rule ID '{rule_id}' is not CUS-XXX-00")
        if rule_id in seen:
            errors.append(f"{place}: quality rule ID {rule_id} is used twice")
        seen.add(rule_id)
        extra = set(rule) - RULE_KEYS
        if extra:
            errors.append(
                f"{place}: {rule_id} holds {', '.join(sorted(extra))};"
                " rule text and thresholds belong in the workflow"
            )
        if (
            rule.get("type") != "custom"
            or rule.get("engine") != "rule-workflow"
            or rule.get("implementation") != rule_id
        ):
            errors.append(f"{place}: {rule_id} must only refer to the rule workflow")

    not_covered = [
        entry["id"] for entry in _custom(contract, "cdesNotCovered") or []
    ]
    for cde in sorted(CDE_IDS):
        places = cde_places.get(cde, [])
        if len(places) > 1:
            errors.append(f"{cde} is on more than one field: {', '.join(places)}")
        if places and cde in not_covered:
            errors.append(f"{cde} is on a field and also listed as not covered")
        if not places and cde not in not_covered:
            errors.append(f"{cde} is neither on a field nor listed as not covered")
    for cde in sorted((set(cde_places) | set(not_covered)) - CDE_IDS):
        errors.append(f"{cde} is not in the critical data element register")
    return errors


def certification_blockers(contract):
    blockers = []
    if contract.get("status") != "active":
        blockers.append(f"status is '{contract.get('status')}', not 'active'")
    owner = _owner(contract)
    if owner and owner.get("username") == "unassigned":
        blockers.append("the owner is a role; no person is named")
    return blockers


def validate(contract, schema):
    """Return the errors. Platform rules run only once the schema passes."""
    return schema_errors(contract, schema) or platform_errors(contract)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Validate a data contract.")
    parser.add_argument("contract", nargs="?", type=Path, default=DEFAULT_CONTRACT)
    args = parser.parse_args(argv)

    contract = yaml.safe_load(args.contract.read_text(encoding="utf-8"))
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    errors = validate(contract, schema)
    if errors:
        print(f"INVALID: {args.contract.name}, {len(errors)} error(s)")
        for error in errors:
            print(f"  - {error}")
        return 1

    tables = contract["schema"]
    print(
        f"VALID: {args.contract.name}: {len(tables)} tables,"
        f" {sum(len(t['properties']) for t in tables)} fields,"
        f" {len(list(_rules(contract)))} quality rule IDs"
    )
    for blocker in certification_blockers(contract):
        print(f"  Not ready for certification: {blocker}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
