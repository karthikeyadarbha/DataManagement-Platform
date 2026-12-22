"""Find the rules whose source text has changed.

Each section of each source document is reduced to a short hash. The hashes in
source.baseline.yaml are those of the text the rules were last checked against. When a
document is replaced, this compares the new text with the baseline and lists the
sections that changed, were added or went missing, and the drafted rules that cite
them. It never changes a rule: someone re-drafts those, and then runs --accept to say
the rules now match the text.

A change in layout only (spacing, page breaks) is not a change: text is compared as
words.

  python changes.py            # report; exit 1 if anything changed
  python changes.py --accept   # record the current text as the one the rules match
"""

import hashlib
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rules_tool  # noqa: E402
import standards_tool  # noqa: E402

BASELINE = HERE / "source.baseline.yaml"
NOTE = ("Hashes of the source text the drafted rules were last checked against. "
        "Written by changes.py --accept after a person has re-checked the rules.")


def digest(text):
    return hashlib.sha256(rules_tool.normal(text).encode("utf-8")).hexdigest()[:16]


def current(standards=None, bcbs=None):
    """({section key: hash}, {section key: text}) of every source, or None if unreadable."""
    standards = standards or yaml.safe_load(standards_tool.REGISTER.read_text(encoding="utf-8"))
    bcbs = bcbs or yaml.safe_load(rules_tool.REGISTER.read_text(encoding="utf-8"))
    texts = {}
    for name, source in standards["sources"].items():
        sections = standards_tool.document_sections(source)
        if sections is None:
            return None
        texts.update({f"{name} section {n}": t for n, t in sections.items()})
    raw = rules_tool.source_text(bcbs)
    if raw is None:
        return None
    parts = rules_tool.sections(raw)
    for kind, found in zip(("paragraph", "footnote", "principle"), parts):
        texts.update({f"BCBS239 {kind} {n}": t for n, t in found.items()})
    return {k: digest(t) for k, t in texts.items()}, texts


def citations(standards, bcbs):
    """{section key: [rule ids]} for every section a drafted rule cites."""
    found = {}
    for rule in standards["rules"]:
        for place in [rule["where"]] + ([rule["also"]] if "also" in rule else []):
            found.setdefault(f"{place['doc']} section {place['section']}", []).append(rule["id"])
    for rule in bcbs["rules"]:
        for place in [rule["where"]] + ([rule["also"]] if "also" in rule else []):
            for kind in ("paragraph", "footnote", "principle"):
                if kind in place:
                    found.setdefault(f"BCBS239 {kind} {place[kind]}", []).append(rule["id"])
    return {k: sorted(set(v)) for k, v in found.items()}


def compare(baseline, now, cited):
    """What differs between the baseline and the text now, and the rules it touches."""
    changed = sorted(k for k in now if k in baseline and now[k] != baseline[k])
    added = sorted(k for k in now if k not in baseline)
    removed = sorted(k for k in baseline if k not in now)
    touched = sorted({r for k in changed + removed for r in cited.get(k, [])})
    return {"changed": changed, "added": added, "removed": removed,
            "rules": touched, "cited": cited,
            "uncited": sorted(k for k in changed + added + removed if k not in cited)}


def report(found):
    """Plain lines for a person; empty if nothing changed."""
    if not (found["changed"] or found["added"] or found["removed"]):
        return []
    out = []
    for label, keys in (("Changed", found["changed"]), ("Missing now", found["removed"]),
                        ("New", found["added"])):
        for key in keys:
            rules = found["cited"].get(key)
            out.append(f"{label}: {key}" + (f" (cited by {', '.join(rules)})" if rules
                                            else " (no rule cites it)"))
    if found["rules"]:
        out.append(f"Re-check these rules against the new text: {', '.join(found['rules'])}")
    if found["uncited"]:
        out.append("Sections no rule cites have changed too. Read them: a new requirement"
                   " may be in one.")
    return out


def load_baseline():
    if not BASELINE.exists():
        return None
    return yaml.safe_load(BASELINE.read_text(encoding="utf-8"))["sections"]


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    standards = yaml.safe_load(standards_tool.REGISTER.read_text(encoding="utf-8"))
    bcbs = yaml.safe_load(rules_tool.REGISTER.read_text(encoding="utf-8"))
    read = current(standards, bcbs)
    if read is None:
        print("Cannot read a source PDF. Check the paths in the registers and install"
              " pdftotext (poppler).")
        return 2
    now, _ = read
    if "--accept" in args:
        BASELINE.write_text(yaml.safe_dump({"note": NOTE, "sections": dict(sorted(now.items()))},
                                           sort_keys=False, width=100), encoding="utf-8")
        print(f"Recorded {len(now)} sections as the text the rules match.")
        return 0
    baseline = load_baseline()
    if baseline is None:
        print("No baseline yet. Run with --accept once the rules have been checked.")
        return 3
    lines = report(compare(baseline, now, citations(standards, bcbs)))
    if lines:
        print("\n".join(lines))
        print("When the rules are re-drafted and checked, run changes.py --accept.")
        return 1
    print(f"Source text is unchanged: {len(now)} sections match the baseline.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
