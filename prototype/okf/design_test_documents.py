"""TEST of the design "convert to clause files when a document changes".

Pass marks, set before the first run:
  1. all four documents split automatically, with no piece over 300 words
  2. a new version flags exactly the rules whose paragraph changed
  3. (design_test_agent.py) the right paragraph reaches the model in 10 of 12
     questions, and in at least 3 more than today
  4. each document converts in under a minute with no hand fixes

This script tests 1, 2 and 4, and writes the pieces the agent test reads.

  python design_test_documents.py
"""

import difflib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "rules"))
import rules_tool

SHAREPOINT = HERE.parent / "sharepoint"
OUT = SHAREPOINT / "okf" / "pieces.json"
BCBS = "regulatory/bcbs239.pdf"
DIVISION = ("standards/CPB-DG-STD-001-data-governance-charter.pdf",
            "standards/CPB-DG-ART-003-cde-register-and-contract-pack.pdf",
            "procedures/CPB-DG-SOP-002-stewardship-and-dq-incident-sop.pdf")
# a heading numbered at the margin; indented numbers are steps in a list
HEADING = re.compile(r"^\s{0,3}(\d{1,2})\.\s+[A-Z]")


def pdf_text(path):
    return subprocess.run(["pdftotext", "-layout", str(path), "-"],
                          capture_output=True, text=True, check=True).stdout


def by_heading(text):
    """[(number, text)] for a document with numbered headings."""
    pieces, number, lines = [], 0, []
    for line in text.replace("\f", "\n").split("\n"):
        if re.search(r"Page \d+ of \d+", line):
            continue
        found = HEADING.match(line)
        if found:
            pieces.append((number, rules_tool.normal(" ".join(lines))))
            number, lines = int(found.group(1)), []
        lines.append(line)
    pieces.append((number, rules_tool.normal(" ".join(lines))))
    return [p for p in pieces if p[1]]


def changed_rules(rules, old, new):
    """Rule IDs whose cited paragraph changed, compared two ways."""
    cited = {r["id"]: {c["paragraph"] for c in (r["where"], r.get("also", {}))
                       if "paragraph" in c} for r in rules}
    by_number = {n for n in old if new.get(n) != old[n]}
    unused = list(new.values())
    for body in old.values():  # identical text is unchanged, wherever it moved
        if body in unused:
            unused.remove(body)
    moved_or_same = set(new.values())
    by_content = {n for n, body in old.items() if body not in moved_or_same}
    flag = lambda numbers: sorted(i for i, c in cited.items() if c & numbers)
    def alike(a, b):  # by words; difflib's shortcut for long text misleads here
        return difflib.SequenceMatcher(None, a.split(), b.split(), autojunk=False).ratio()

    reworded = {n for n in by_content if any(alike(old[n], b) >= 0.6 for b in unused)}
    return flag(by_number), flag(by_content), reworded, by_content - reworded


def main():
    register = yaml.safe_load(rules_tool.REGISTER.read_text(encoding="utf-8"))
    print("## 1 and 4: splitting the four documents\n")
    print("| Document | Pieces | Middle size | Largest | Over 300 words | Seconds |")
    print("| --- | --- | --- | --- | --- | --- |")
    pieces = {}
    for name in (BCBS, *DIVISION):
        started = time.time()
        text = pdf_text(SHAREPOINT / name)
        if name == BCBS:
            paragraphs, footnotes, principles = rules_tool.sections(text)
            found = [(n, t) for n, t in sorted(paragraphs.items())]
            found += [(None, t) for t in (*principles.values(), *footnotes.values())]
        else:
            found = by_heading(text)
        seconds = time.time() - started
        pieces[name] = [{"number": n, "text": t} for n, t in found]
        sizes = sorted(len(t.split()) for _, t in found)
        print(f"| {Path(name).stem[:22]} | {len(found)} | {sizes[len(sizes) // 2]}"
              f" | {sizes[-1]} | {sum(s > 300 for s in sizes)} | {seconds:.1f} |")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(pieces), encoding="utf-8")

    table = pdf_text(SHAREPOINT / DIVISION[1])
    register_piece = max(pieces[DIVISION[1]], key=lambda p: len(p["text"]))["text"]
    print(f"\nCritical data elements inside the largest piece of ART-003: "
          f"{len(set(re.findall(r'CDE-0[0-9][0-9]', register_piece)))} of "
          f"{len(set(re.findall(r'CDE-0[0-9][0-9]', table)))}")
    start = register_piece.find("CDE-004")
    print(f"How one row of its table reads: \"{register_piece[start:start + 230]}\"")

    print("\n## 2: a new version of BCBS 239 (made up: one reworded, one added,"
          " one removed)\n")
    old = {p["number"]: p["text"] for p in pieces[BCBS] if p["number"]}
    bodies = []
    for number, body in old.items():
        if number == 36:
            body = body.replace("should", "must") + " Exceptions must be recorded."
        if number != 53:
            bodies.append(body)
        if number == 40:
            bodies.append("A bank should name one accountable owner for every risk"
                          " data element that it reports to its board.")
    new = dict(enumerate(bodies, 1))  # an added paragraph renumbers the rest
    rules = register["rules"]
    by_number, by_content, reworded, removed = changed_rules(rules, old, new)
    truth = sorted(r["id"] for r in rules
                   if {36, 53} & {c.get("paragraph") for c in (r["where"], r.get("also", {}))})
    print(f"Rules that really need another look: {len(truth)} ({', '.join(truth)})\n")
    print("| How the change is found | Rules flagged | Wrongly flagged | Missed |")
    print("| --- | --- | --- | --- |")
    for label, flagged in (
            ("Ordinary index: the file changed", [r["id"] for r in rules]),
            ("Clause files, compared by number", by_number),
            ("Clause files, compared by wording", by_content)):
        print(f"| {label} | {len(flagged)} | {len(set(flagged) - set(truth))}"
              f" | {len(set(truth) - set(flagged))} |")
    print(f"\nBy wording: reworded paragraph(s) {sorted(reworded)},"
          f" removed {sorted(removed)}.")


if __name__ == "__main__":
    main()
