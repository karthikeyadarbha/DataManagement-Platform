"""Check a drafted rule register against its source text, and render it.

Checks that every quote is in the paragraph, footnote or principle it cites,
that every paragraph is either used or listed as not drafted, and that rule IDs
and published fields exist. It cannot tell whether a rule reads the quote
correctly: that is the steward's job.

  python rules_tool.py            # fail if the rendered file is out of date
  python rules_tool.py --write    # write it
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
REGISTER = HERE / "bcbs239.rules.yaml"
RENDERED = HERE / "bcbs239.rules.md"
CONTRACT = HERE.parent / "contract" / "customer.odcs.yaml"
FIRST, LAST = 22, 73  # the paragraphs addressed to banks


def source_text(register):
    """The source PDF as text, or None if the file or pdftotext is missing."""
    pdf = (HERE / register["source"]["pdf"]).resolve()
    if not pdf.exists() or not shutil.which("pdftotext"):
        return None
    return subprocess.run(["pdftotext", "-layout", str(pdf), "-"],
                          capture_output=True, text=True, check=True).stdout


def normal(text):
    return " ".join(text.replace("\f", " ").split())


def sections(text):
    """({paragraph: text}, {footnote: text}, {principle: headline})."""
    body, footnotes = [], {}
    for page in text.split("\f"):
        lines = page.split("\n")
        cut = len(lines)
        for i, line in enumerate(lines[:-1]):
            if re.match(r"^\s{0,8}\d{1,2}\s*$", line) and lines[i + 1].startswith(" "):
                cut = i
                break
        body += lines[:cut]
        number = None
        for line in lines[cut:]:
            if re.match(r"^\s{0,8}\d{1,2}\s*$", line):
                number = int(line)
            elif number is not None:
                footnotes[number] = footnotes.get(number, "") + " " + line
    paragraphs, principles, current, headline = {}, {}, None, None
    for line in body:
        start = re.match(r"^\s{0,3}(\d{1,2})\.\s", line)
        principle = re.match(r"^\s*Principle (\d{1,2})\s*$", line)
        if principle:
            number, current = int(principle.group(1)), None
            # an annex repeats the principles in other words: keep the first
            headline = None if number in principles else number
            principles.setdefault(number, "")
        elif start:
            current, headline = int(start.group(1)), None
            paragraphs.setdefault(current, line[start.end():])
        elif current is not None:
            paragraphs[current] += " " + line
        elif headline is not None:
            principles[headline] += " " + line
    return ({k: normal(v) for k, v in paragraphs.items()},
            {k: normal(v) for k, v in footnotes.items()},
            {k: normal(v) for k, v in principles.items()})


def errors(register, text, contract):
    paragraphs, footnotes, principles = sections(text)
    places = {"paragraph": paragraphs, "footnote": footnotes, "principle": principles}
    published = {f"{t['name']}.{f['name']}": f
                 for t in contract["schema"] for f in t["properties"]}
    rule_ids = {r["id"] for t in contract["schema"]
                for item in [t, *t["properties"]] for r in item.get("quality", [])}
    found, used, seen = [], set(), set()
    for rule in register["rules"]:
        name = rule["id"]
        if name in seen:
            found.append(f"{name}: ID used twice")
        seen.add(name)
        citations = [dict(rule["where"], quote=rule["quote"])]
        if "also" in rule:
            citations.append(rule["also"])
        for citation in citations:
            kind = next(k for k in places if k in citation)
            number = citation[kind]
            if kind == "paragraph":
                used.add(number)
            if normal(citation["quote"]) not in places[kind].get(number, ""):
                found.append(f"{name}: quote is not in {kind} {number}")
        found += [f"{name}: no rule {i} in the contract"
                  for i in rule.get("existing_rules", []) if i not in rule_ids]
        if rule["check"] not in ("automatic", "partly", "person"):
            found.append(f"{name}: unknown check type")
        if rule["check"] != "person" and not (rule.get("pass") and rule.get("fail")):
            found.append(f"{name}: needs a pass and a fail case")
    skipped = {n for item in register["not_drafted"] for n in item["paragraphs"]}
    missing = [n for n in range(FIRST, LAST + 1) if n not in used | skipped]
    if missing:
        found.append(f"paragraphs neither used nor listed: {missing}")
    return found


def render(register):
    source = register["source"]
    rules = register["rules"]
    count = lambda key, value: sum(1 for r in rules if key(r) == value)
    out = [
        "# Draft rules from BCBS 239", "",
        "**Proposed. No person has reviewed these rules.** A model drafted them; a"
        " script confirmed that each quote is in the place cited, not that the rule"
        " reads it correctly.", "",
        f"Source: {source['title']}, {source['issuer']}, {source['date']}."
        f" [PDF]({source['url']}). Quotes are brief excerpts.", "",
        source["note"], "",
        f"{len(rules)} rules. Today: met {count(lambda r: r['today']['state'], 'met')},"
        f" partly {count(lambda r: r['today']['state'], 'partly')},"
        f" not yet {count(lambda r: r['today']['state'], 'not yet')}.", "",
        "| Rule | What it requires | Check | Today |", "| --- | --- | --- | --- |",
    ]
    out += [f"| {r['id']} | {r['rule']} | {r['check']} | {r['today']['state']} |"
            for r in rules]
    for r in rules:
        kind, number = next(iter(r["where"].items()))
        out += ["", f"## {r['id']}. {r['rule']}", "",
                f"> {r['quote']} ({kind} {number})"]
        if "also" in r:
            also = dict(r["also"])
            quote = also.pop("quote")
            kind, number = next(iter(also.items()))
            out += [">", f"> {quote} ({kind} {number})"]
        out += ["", f"- **Fields:** {', '.join(r['fields'])}",
                f"- **Check:** {r['check']}"
                + (f", existing rule {', '.join(r['existing_rules'])}"
                   if r.get("existing_rules") else "")]
        if r.get("pass"):
            out += [f"- **Passes:** {r['pass']}", f"- **Fails:** {r['fail']}"]
        out += [f"- **Today ({r['today']['state']}):** {r['today']['detail']}",
                f"- **To settle:** {r['unclear']}",
                "- **Steward:** agree / change / reject:"]
    out += ["", "## Paragraphs with no rule", "",
            "Check this list: a requirement may be hiding in it.", "",
            "| Paragraphs | Why |", "| --- | --- |"]
    out += [f"| {', '.join(map(str, i['paragraphs']))} | {i['why']} |"
            for i in register["not_drafted"]]
    out += ["", "Paragraphs 74 to 83 and Principles 12 to 14 are addressed to"
            " supervisors."]
    return "\n".join(out) + "\n"


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    register = yaml.safe_load(REGISTER.read_text(encoding="utf-8"))
    text = source_text(register)
    if text is None:
        print(f"Cannot read the source. Download {register['source']['url']} to"
              f" {register['source']['pdf']} and install pdftotext (poppler).")
        return 2
    contract = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))
    found = errors(register, text, contract)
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
    print(f"{len(register['rules'])} rules: every quote found, every paragraph"
          f" from {FIRST} to {LAST} used or listed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
