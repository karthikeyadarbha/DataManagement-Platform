"""Have a local model draft which register element each source column holds.

  python draft_mappings.py [--model llama3.1:8b]

The model sees column names, types and counts, and the register's names and
definitions; never a value. It is asked twice: which element, then yes or no on
that one, because asked once it rarely answers "none". Its answers go to the
portal as drafts: a steward checks each one and the owner approves it. Needs prototype/workflow/.env loaded,
a scan (scan_sources.py) and Ollama on this Mac (see README.md).
"""

import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "workflow"))

import manage
import store

OLLAMA = "http://127.0.0.1:11434/api/chat"  # this machine only
MODEL = "llama3.1:8b"
INSTRUCTIONS = (
    "You map columns of a bank's source systems to the critical data elements in"
    " a register. Pick the one element whose definition matches what the column"
    " itself holds. Most technical and reference columns match none: answer"
    " 'none' unless the definition clearly fits. Do not pick an element only"
    " because it is about the same subject. Give one short sentence of reason."
)
CHECK = (
    "You check a proposed mapping. Answer yes only if every value in the column"
    " would itself be an instance of the element as defined. An identifier of"
    " something else, a code, a unit or an attribute about the same subject is no."
)


def question(source, column, elements):
    listed = "\n".join(f"{e['cde']} {e['name']}: {e['definition']}"
                       for e in elements.values())
    others = ", ".join(c["name"] for c in source["columns"])
    return (f"Register:\n{listed}\n\nSystem: {source['name']}\nIts columns: {others}\n"
            f"Column to map: {column['name']}\nType: {column['type']}. Rows:"
            f" {source['row_count']}, blank: {column['blank']}, different values:"
            f" {column['distinct']}.")


def check_question(source, column, element):
    return (f"Column: {column['name']} ({column['type']}) in the {source['name']}.\n"
            f"Element: {element['name']}: {element['definition']}\n"
            "Does this column hold this element?")


def ask(model, instructions, prompt, field, choices):
    """The model's answer, with the field held to the choices by the format."""
    body = {
        "model": model, "stream": False,
        "options": {"temperature": 0, "num_ctx": 8192},
        "messages": [{"role": "system", "content": instructions},
                     {"role": "user", "content": prompt}],
        "format": {"type": "object", "required": ["reason", field],
                   "properties": {"reason": {"type": "string"},
                                  field: {"type": "string", "enum": choices}}},
    }
    request = urllib.request.Request(
        OLLAMA, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.loads(json.load(response)["message"]["content"])


def draft(sources, elements, model, answer=ask):
    """(drafts for the portal, columns the model gave no usable answer for)."""
    drafts, failed = [], []
    choices = [*elements, store.NO_ELEMENT]
    for source in sources:
        for column in source["columns"]:
            name = f"{source['source_id']}.{column['name']}"
            try:
                found = answer(model, INSTRUCTIONS,
                               question(source, column, elements), "element", choices)
                element_id = found["element"]
                reason = str(found["reason"]).strip()[:300]
                if element_id not in choices:
                    raise ValueError("not in the list")
                suggested = elements.get(element_id)
                agreed = None
                if suggested:
                    verdict = answer(
                        model, CHECK, check_question(source, column, suggested),
                        "answer", ["yes", "no"])["answer"]
                    if verdict not in ("yes", "no"):
                        raise ValueError("neither yes nor no")
                    agreed = verdict == "yes"
                    if not agreed:
                        element_id = store.NO_ELEMENT
            except (OSError, ValueError, KeyError, TypeError):
                failed.append(name)
                continue
            element = elements.get(element_id)
            owner, basis = store.mapping_owner(element, source["owner"])
            evidence = [
                ("Column", f"{column['name']} in the {source['name']}"),
                ("Scan", f"{column['type']}; {source['row_count']} rows,"
                         f" {column['blank']} blank, {column['distinct']} different"),
                ("Drafted by", model),
            ]
            if suggested:
                evidence += [
                    ("First suggestion", f"{suggested['cde']} {suggested['name']}:"
                                         f" {suggested['definition']}"),
                    ("Second check", "agreed" if agreed else
                     "did not agree, so drafted as none. Look at the first"
                     " suggestion: the check is sometimes wrong."),
                ]
            evidence.append(("Model's reason (not checked)", reason))
            drafts.append({
                "id": store.mapping_id(source["source_id"], column["name"]),
                "kind": "mapping",
                "title": f"{source['name']}: {column['name']}",
                "statement": store.mapping_wording(
                    column["name"], source["name"], element_id,
                    element and element["name"]),
                "element": element_id, "evidence": evidence, "owner": owner,
                "owner_basis": basis, "first_batch": False, "open_question": None,
            })
    return drafts, failed


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", default=MODEL, help="a model in Ollama")
    args = parser.parse_args(argv)

    os.environ.setdefault("DB_PORT", "5434")  # the portal
    with store.connect() as portal:
        sources = [s for s in store.latest_scan(portal) if not s["problem"]]
        elements = store.elements(portal)
    if not sources or not elements:
        print("Nothing to map: scan the sources first and load the glossary.")
        return 1
    drafts, failed = draft(sources, elements, args.model)
    with manage.owner_connection() as conn:
        added, redrafted = manage.sync_items(conn, drafts, keep_submitted=True)
    for item in drafts:
        print(f"{item['id'].split(':', 1)[1]:<32}{item['element']}")
    print(f"{len(added)} new drafts, {len(redrafted)} changed.")
    if failed:
        print("No usable answer for: " + ", ".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
