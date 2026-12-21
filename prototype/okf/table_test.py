"""TEST: can the 25-row data element register be read from its PDF, unchanged?

The PDF is left as it is. Its table is read with pdfplumber and each row is
compared, cell by cell, with the file the corrected PDF was made from
(../sharepoint/corrections/), and then with the glossary.

  .venv/bin/python table_test.py
"""

import re
import time
import unicodedata
from pathlib import Path

import pdfplumber
import yaml

HERE = Path(__file__).resolve().parent
PROTOTYPE = HERE.parent
SHAREPOINT = PROTOTYPE / "sharepoint"
PDFS = {
    "Original upload, v1.0": "originals/CPB-DG-ART-003-v1.0.pdf",
    "Corrected, v1.1": "standards/CPB-DG-ART-003-cde-register-and-contract-pack.pdf",
}
KEY = SHAREPOINT / "corrections" / "CPB-DG-ART-003.md"
COLUMNS = ("id", "term", "domain", "classification", "definition", "owner")


def squeeze(text):
    """Text without spacing or mark-up, so that line breaks do not count."""
    return re.sub(r"[\s`*]", "", unicodedata.normalize("NFKC", text or "")).lower()


CLASSES = ("INTERNAL", "CONFIDENTIAL-COMM", "RESTRICTED-PRIVATE-VIP", "MNPI-WALLED")


def cell_text(page, box):
    """The cell's text, putting back a word the browser broke across two lines.

    A break is mid-word if the line ends in a hyphen, or if the line is full to
    the edge and the two halves together could not have fitted on one line.
    """
    if box is None:
        return ""
    lines = page.within_bbox(box, strict=False).extract_text_lines()
    if not lines:
        return ""
    pad = min(line["x0"] for line in lines) - box[0]
    inner = box[2] - box[0] - 2 * pad
    text = lines[0]["text"]
    for before, after in zip(lines, lines[1:]):
        last = [c for c in before["chars"]]
        head, tail = before["text"].split()[-1], after["text"].split()[0]
        width = sum(c["width"] for c in last[-len(head):])
        width += sum(c["width"] for c in after["chars"][:len(tail)])
        full = box[2] - pad - before["x1"] < after["chars"][0]["width"]
        mid_word = before["text"].endswith("-") or (full and width > inner)
        text += ("" if mid_word else " ") + after["text"]
    return text


def plain_text(cell):
    """A line break becomes a space, except after a hyphen."""
    return re.sub(r"-\n", "-", cell or "").replace("\n", " ").strip()


def from_pdf(path, rejoin=True):
    """([{column: text}] for rows starting with an element ID, IDs in the text).

    The very first run matched IDs before repairing "CDE-" / "001" broken over
    two lines, and read no rows from v1.0.
    """
    rows, mentioned = [], set()
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            mentioned |= set(re.findall(r"CDE-\d{3}",
                                        re.sub(r"\s", "", page.extract_text() or "")))
            for table in page.find_tables():
                for row, cells in zip(table.rows, table.extract()):
                    element = re.sub(r"\s", "", cells[0] or "")
                    if not re.fullmatch(r"CDE-\d{3}", element):
                        continue
                    cells = [element] + [
                        cell_text(page, box) if rejoin else plain_text(old)
                        for box, old in zip(row.cells[1:], cells[1:])]
                    cells = [unicodedata.normalize("NFKC", c) for c in cells]
                    rows.append(dict(zip(COLUMNS, cells), cells=len(cells)))
    return rows, mentioned


def spaced(text):
    """Text with its word spacing kept; mark-up and doubled spaces removed."""
    text = unicodedata.normalize("NFKC", text or "")
    return " ".join(re.sub(r"[`*]", "", text).split()).lower()


def answer_key():
    rows = {}
    for line in KEY.read_text(encoding="utf-8").splitlines():
        if re.match(r"\| CDE-\d{3} \|", line):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            rows[cells[0]] = dict(zip(COLUMNS, cells))
    return rows


def doubts(rows, mentioned, owners):
    """What would stop the pipeline publishing: a check needing no answer key."""
    found = [] if rows else ["no rows were read"]
    found += [f"{e}: in the text but not read as a row"
              for e in sorted(mentioned - {r["id"] for r in rows})]
    found += [f"{r['id']}: unknown classification '{r.get('classification')}'"
              for r in rows if r.get("classification") not in CLASSES]
    ids = [r["id"] for r in rows]
    if ids != [f"CDE-{n:03}" for n in range(1, len(rows) + 1)]:
        found.append("IDs are not in sequence")
    found += [f"{r['id']}: wrong number of cells" for r in rows if r["cells"] != 6]
    found += [f"{r['id']}: empty cell" for r in rows
              if not all(r.get(c) for c in COLUMNS)]
    found += [f"{r['id']}: unknown owner '{r.get('owner')}'" for r in rows
              if squeeze(r.get("owner")) not in owners]
    return found


def main():
    key = answer_key()
    glossary = yaml.safe_load(
        (PROTOTYPE / "model" / "customer.glossary.yaml").read_text(encoding="utf-8"))
    terms = {t["cde"]: t for t in glossary["terms"] if t.get("cde")}
    owners = {squeeze(r["owner"]) for r in key.values()}

    print(f"## Reading the register table ({len(key)} rows in the answer key)\n")
    print("| PDF | How | Rows found | Cells right, spacing ignored | Cells right,"
          " spacing too | Doubts raised | Seconds |")
    print("| --- | --- | --- | --- | --- | --- | --- |")
    read, differences = {}, []
    for label, name in PDFS.items():
        for how, joined in (("Line breaks as spaces", False), ("Broken words rejoined", True)):
            started = time.time()
            rows, mentioned = from_pdf(SHAREPOINT / name, joined)
            seconds = time.time() - started
            got = {r["id"]: r for r in rows}
            if joined:
                read[label] = got
            loose = strict = 0
            for element, expected in key.items():
                for column in COLUMNS:
                    value = got.get(element, {}).get(column)
                    loose += squeeze(value) == squeeze(expected[column])
                    same = spaced(value) == spaced(expected[column])
                    strict += same
                    if joined and not same:
                        kind = ("spacing only" if squeeze(value)
                                == squeeze(expected[column]) else "different words")
                        differences.append(
                            (label, element, column, expected[column], value, kind))
            total = len(key) * len(COLUMNS)
            print(f"| {label} | {how} | {len(rows)} of {len(key)} | {loose} of {total}"
                  f" | {strict} of {total} | {len(doubts(rows, mentioned, owners))} |"
                  f" {seconds:.1f} |")

    print(f"\n## Cells that differ, broken words rejoined: {len(differences)}\n")
    for label, element, column, expected, value, kind in differences:
        print(f"- {label}, {element}, {column} ({kind}):\n  - key: {expected}"
              f"\n  - read: {value}")

    first, second = (read[label] for label in PDFS)
    changed = sorted(e for e in key if any(
        squeeze(first.get(e, {}).get(c)) != squeeze(second.get(e, {}).get(c))
        for c in COLUMNS))
    print("\n## v1.0 against v1.1, both read from the PDF, spacing ignored\n")
    print(f"Rows that changed: {', '.join(changed)}. The documented changes to the"
          " register are C1 (CDE-004) and C2 (CDE-011).")

    print("\n## The corrected PDF's rows against the glossary\n")
    rows = read["Corrected, v1.1"]
    for column, field in (("term", "name"), ("owner", "owner"),
                          ("definition", "definition")):
        differs = sorted(e for e, r in rows.items()
                         if squeeze(r[column]) != squeeze(terms.get(e, {}).get(field)))
        print(f"- {column}: {len(rows) - len(differs)} of {len(rows)} the same"
              + (f"; differ: {', '.join(differs)}" if differs else ""))
    for element in sorted(rows):
        mine, theirs = rows[element]["definition"], terms[element]["definition"]
        if squeeze(mine) != squeeze(theirs):
            print(f"\n{element}\n  register: {mine}\n  glossary: {theirs}")


if __name__ == "__main__":
    main()
