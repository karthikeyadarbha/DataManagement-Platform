"""The concepts, relations and rules that the portal reviews.

The portal and the governance assistant both build an item's wording here, so
"approved" means that this exact wording was approved.
"""

from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
OWNERS = HERE / "customer.owners.yaml"
CONCEPTS = HERE.parent / "ontology" / "customer.concepts.yaml"
RULES = HERE.parent / "rules" / "bcbs239.rules.yaml"
STANDARDS = HERE.parent / "rules" / "standards.rules.yaml"
EXPOSURE = {
    "yes": "It counts towards client exposure.",
    "no": "It does not count towards client exposure.",
    "undecided": "Whether it counts towards client exposure is undecided.",
}


def read(path):
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def _concept_wording(concept, labels, disjoint):
    parent = concept.get("parent")
    words = [f"{concept['label']} is a kind of {labels[parent]}." if parent
             else f"{concept['label']} is a business concept."]
    for group in disjoint:
        if concept["id"] in group:
            others = " or ".join(labels[i] for i in group if i != concept["id"])
            words.append(f"Nothing is both {concept['label']} and {others}.")
    if concept.get("exposure"):
        words.append(EXPOSURE[concept["exposure"]])
    return " ".join(words)


def _concept_items(concepts, terms):
    labels = {c["id"]: c["label"] for c in concepts["concepts"]}
    for concept in concepts["concepts"]:
        evidence = [("Model entity", concept["entity"])]
        term = terms.get(concept.get("term"))
        if term:
            evidence.append(("Glossary term",
                             f"{term['name']}: {term['definition']}"))
        if concept.get("basis"):
            evidence.append(("Why", concept["basis"]))
        yield {
            "id": f"concept:{concept['id']}", "kind": "concept",
            "title": concept["label"],
            "statement": _concept_wording(concept, labels,
                                          concepts.get("disjoint", [])),
            "evidence": evidence, "open_question": concept.get("open_question"),
        }
    properties = {p["id"]: p for p in concepts["properties"]}
    for item in concepts["properties"]:
        sentence = (f"{labels[item['domain']]} {item['label']}"
                    f" {labels[item['range']]}")
        yield {
            "id": f"relation:{item['id']}", "kind": "relation",
            "title": sentence, "statement": sentence + ".",
            "evidence": [("From", labels[item["domain"]]),
                         ("To", labels[item["range"]])],
            "open_question": item.get("open_question"),
        }
    for rule in concepts["rules"]:
        relation = properties[rule["property"]]
        count = {"exactly": "exactly", "min": "at least", "max": "at most"}
        yield {
            "id": f"constraint:{rule['concept']}.{rule['property']}",
            "kind": "model rule",
            "title": f"{labels[rule['concept']]} {relation['label']}"
                     f" {labels[relation['range']]}",
            "statement": rule["meaning"],
            "evidence": [("Limit", f"{count[rule['kind']]} {rule['count']}"),
                         ("Relation", f"{labels[relation['domain']]}"
                                      f" {relation['label']}"
                                      f" {labels[relation['range']]}")],
            "open_question": relation.get("open_question"),
        }


def _rule_items(register):
    for rule in register["rules"]:
        statement = rule["rule"]
        if rule.get("pass"):
            statement += f"\nPasses: {rule['pass']}\nFails: {rule['fail']}"
        if "sources" in register:  # the standard and the procedure
            where = rule["where"]
            source = register["sources"][where["doc"]]["title"]
            place = f"{source}, section {where['section']}"
            scope = ("Applies to", rule["applies_to"])
        else:  # a regulation numbered by paragraph
            kind, number = next(iter(rule["where"].items()))
            place = f"{register['source']['title']}, {kind} {number}"
            scope = ("Fields", ", ".join(rule["fields"]))
        evidence = [("Source", place), ("Quote", rule["quote"])]
        if "also" in rule:
            evidence.append(("Also", rule["also"]["quote"]))
        evidence += [
            scope,
            ("How it is checked", rule["check"]),
            ("Where we are",
             f"{rule['today']['state']}: {rule['today']['detail']}"),
            ("To settle", rule["unclear"]),
        ]
        yield {
            "id": f"rule:{rule['id']}", "kind": "quality rule",
            "title": f"{rule['id']}: {rule['rule']}", "statement": statement,
            "evidence": evidence, "open_question": None,
        }


def build(concepts, registers, owners, glossary):
    """Every item to review, with its proposed owner role. First batch first.

    registers is one rule register or a list of them.
    """
    terms = {t["id"]: t for t in glossary["terms"]}
    if isinstance(registers, dict):
        registers = [registers]
    items = [*_concept_items(concepts, terms),
             *(i for register in registers for i in _rule_items(register))]
    proposed = owners["owners"]
    missing = {i["id"] for i in items} ^ set(proposed)
    if missing:
        raise ValueError("customer.owners.yaml does not match the items: "
                         + ", ".join(sorted(missing)))
    for item in items:
        entry = proposed[item["id"]]
        item.update(owner=entry["owner"], owner_basis=entry["basis"],
                    first_batch=entry.get("first", False))
    return sorted(items, key=lambda i: not i["first_batch"])


def load(concepts=CONCEPTS, rules=RULES, model_dir=HERE, standards=STANDARDS):
    model_dir = Path(model_dir)
    return build(read(concepts), [read(rules), read(standards)],
                 read(model_dir / OWNERS.name),
                 read(model_dir / "customer.glossary.yaml"))
