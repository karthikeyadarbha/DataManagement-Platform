"""Check rules drafted from the standard and the procedure against their text, and render them.

Checks that every quote is in the section it cites, that rule IDs are unique, that
every section of each document is used by a rule or listed as not drafted, and that
every automatic or partial rule has a pass and a fail case. It cannot tell whether a
rule reads the quote correctly: that is the steward's job.

A quote may hold " ... ": the pieces must appear in that order in the section.

  python standards_tool.py            # fail if the rendered file is out of date
  python standards_tool.py --write    # write it
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from rules_tool import normal  # noqa: E402

REGISTER = HERE / "standards.rules.yaml"
RENDERED = HERE / "standards.rules.md"
STATES = ("met", "partly", "not yet")
CHECKS = ("automatic", "partly", "person")
FOOTER = re.compile(r"^\s*CPB-DG-\S+ v[\d.]+ · .*Page \d+ of \d+\s*$")
HEADING = re.compile(r"^\s{0,3}(\d{1,2})\.\s+\S")
END = "Changes from version"


def document_sections(source):
    """{section number: text} of one PDF, or None if it cannot be read."""
    pdf = (HERE / source["pdf"]).resolve()
    if not pdf.exists() or not shutil.which("pdftotext"):
        return None
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"],
                          capture_output=True, text=True, check=True).stdout
    text = text.split(END)[0]
    found, current = {}, None
    for line in text.replace("\f", "\n").split("\n"):
        if FOOTER.match(line):
            continue
        heading = HEADING.match(line)
        if heading and int(heading.group(1)) == (current or 0) + 1:
            current = int(heading.group(1))
            found[current] = ""
        if current is not None:
            found[current] += " " + line
    return {n: normal(t) for n, t in found.items()}


def quote_in(quote, section):
    """True if the pieces of the quote appear, in order, in the section."""
    at = 0
    for piece in (p.strip() for p in quote.split(" ... ")):
        at = section.find(normal(piece), at)
        if at < 0:
            return False
        at += len(normal(piece))
    return True


def load():
    register = yaml.safe_load(REGISTER.read_text(encoding="utf-8"))
    docs = {name: document_sections(src) for name, src in register["sources"].items()}
    return register, (None if any(d is None for d in docs.values()) else docs)


def errors(register, docs):
    found, used, seen = [], set(), set()
    for rule in register["rules"]:
        name = rule["id"]
        if name in seen:
            found.append(f"{name}: ID used twice")
        seen.add(name)
        citations = [dict(rule["where"], quote=rule["quote"])]
        if "also" in rule:
            citations.append(rule["also"])
        for c in citations:
            doc, number = c["doc"], c["section"]
            used.add(f"{doc} {number}")
            if doc not in docs:
                found.append(f"{name}: unknown document {doc}")
            elif number not in docs[doc]:
                found.append(f"{name}: {doc} has no section {number}")
            elif not quote_in(c["quote"], docs[doc][number]):
                found.append(f"{name}: quote is not in {doc} section {number}")
        if rule["check"] not in CHECKS:
            found.append(f"{name}: unknown check type")
        if rule["check"] != "person" and not (rule.get("pass") and rule.get("fail")):
            found.append(f"{name}: needs a pass and a fail case")
        if rule["today"]["state"] not in STATES:
            found.append(f"{name}: unknown state")
    listed = {i["section"] for i in register["not_drafted"]}
    missing = [f"{d} {n}" for d in docs for n in docs[d]
               if f"{d} {n}" not in used | listed]
    if missing:
        found.append(f"sections neither used nor listed: {missing}")
    return found


def render(register):
    rules = register["rules"]
    count = lambda state: sum(1 for r in rules if r["today"]["state"] == state)
    out = [
        "# Draft rules from the standard and the procedure", "",
        "**Proposed. No person has reviewed these rules.** A model drafted them; a"
        " script confirmed that each quote is in the section cited, not that the rule"
        " reads it correctly.", "",
        "Sources: " + "; ".join(f"{s['title']}, version {s['version']}"
                                for s in register["sources"].values()) + ".", "",
        "Both documents are drafts, and the changes they propose are not approved."
        " A rule built on a changed line says so.", "",
        f"{len(rules)} rules. Today: met {count('met')}, partly {count('partly')},"
        f" not yet {count('not yet')}.", "",
        "| Rule | What it requires | Check | Today |", "| --- | --- | --- | --- |",
    ]
    out += [f"| {r['id']} | {r['rule']} | {r['check']} | {r['today']['state']} |"
            for r in rules]
    for r in rules:
        out += ["", f"## {r['id']}. {r['rule']}", "",
                f"> {r['quote']} ({r['where']['doc']} section {r['where']['section']})"]
        if "also" in r:
            a = r["also"]
            out += [">", f"> {a['quote']} ({a['doc']} section {a['section']})"]
        out += ["", f"- **Applies to:** {r['applies_to']}",
                f"- **Check:** {r['check']}"]
        if r.get("pass"):
            out += [f"- **Passes:** {r['pass']}", f"- **Fails:** {r['fail']}"]
        out += [f"- **Today ({r['today']['state']}):** {r['today']['detail']}",
                f"- **To settle:** {r['unclear']}",
                "- **Steward:** agree / change / reject:"]
    out += ["", "## Sections with no rule", "",
            "Check this list: a requirement may be hiding in it.", "",
            "| Section | Why |", "| --- | --- |"]
    out += [f"| {i['section']} | {i['why']} |" for i in register["not_drafted"]]
    return "\n".join(out) + "\n"


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    register, docs = load()
    if docs is None:
        print("Cannot read a source PDF. Check the paths in the register and install"
              " pdftotext (poppler).")
        return 2
    found = errors(register, docs)
    if found:
        print(f"{len(found)} problem(s)")
        for item in found:
            print(f"  - {item}")
        return 1
    content = render(register)
    if "--write" in args:
        RENDERED.write_text(content, encoding="utf-8")
    elif not RENDERED.exists() or RENDERED.read_text(encoding="utf-8") != content:
        print(f"{RENDERED.name} is out of date. Run with --write.")
        return 1
    print(f"{len(register['rules'])} rules: every quote found, every section used or"
          f" listed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
