"""TEST: write BCBS 239 as one Open Knowledge Format file per numbered clause.

No model is involved: the text is what pdftotext reads, split by the splitter
the rule register is already checked with (../rules/rules_tool.py). The files go
beside the original, under ../sharepoint/okf/, which is not committed.

  python split_clauses.py
"""

import json
import re
import sys
from datetime import date
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "rules"))
import rules_tool

OUT = HERE.parent / "sharepoint" / "okf" / "bcbs239"


def principle_of_paragraphs(text):
    """{paragraph: the principle it sits under}. A section heading ends one."""
    found, current = {}, None
    for line in text.replace("\f", "\n").split("\n"):
        principle = re.match(r"^\s*Principle (\d{1,2})\s*$", line)
        start = re.match(r"^\s{0,3}(\d{1,2})\.\s", line)
        if principle:
            current = int(principle.group(1))
        elif re.match(r"^\s{0,3}(I|II|III|IV|V)\.\s", line):
            current = None
        elif start:
            found.setdefault(int(start.group(1)), current)
    return found


def main():
    register = yaml.safe_load(rules_tool.REGISTER.read_text(encoding="utf-8"))
    text = rules_tool.source_text(register)
    if text is None:
        raise SystemExit("Cannot read the source PDF. Install pdftotext (poppler).")
    paragraphs, footnotes, principles = rules_tool.sections(text)
    under = principle_of_paragraphs(text)
    names = {n: re.split(r"\s+[–-]\s+", t)[0].strip() for n, t in principles.items()}
    OUT.mkdir(parents=True, exist_ok=True)

    clauses = []
    for kind, found in (("paragraph", paragraphs), ("principle", principles),
                        ("footnote", footnotes)):
        for number, body in sorted(found.items()):
            title = f"BCBS 239, {kind} {number}"
            heading = None
            if kind == "paragraph" and under.get(number):
                heading = f"Principle {under[number]} {names[under[number]]}"
            elif kind == "principle":
                heading = f"Principle {number} {names[number]}"
            meta = {
                "type": "Regulatory clause",
                "title": f"{title} ({heading})" if heading else title,
                "status": "draft",
                "generated": {"by": "split_clauses.py", "at": date.today().isoformat()},
                "sources": [{"resource": register["source"]["url"],
                             "title": register["source"]["title"]}],
            }
            name = f"{kind}-{number:03}.md"
            (OUT / name).write_text(
                "---\n" + yaml.safe_dump(meta, sort_keys=False, allow_unicode=True,
                                         width=100)
                + "---\n\n" + body + "\n", encoding="utf-8")
            clauses.append(name)

    (OUT / "index.md").write_text(
        "# BCBS 239 by clause\n\nTrial conversion. Not reviewed by a person.\n\n"
        + "".join(f"- [{n[:-3]}]({n})\n" for n in clauses), encoding="utf-8")
    # for the test's control: the same reading of the PDF, cut the usual way
    (OUT / "pages.json").write_text(json.dumps(text.split("\f")), encoding="utf-8")
    print(f"{len(clauses)} clause files in {OUT}")


if __name__ == "__main__":
    main()
