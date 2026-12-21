"""TEST: does splitting BCBS 239 by clause help the search find the right text?

Each of the 22 drafted rules is put as a question. The search is the assistant's
own (../mcp/library.py); only the way BCBS 239 is cut changes. A question is
answered if the passage the rule quotes is among those returned.

Run inside the assistant's container, from ../mcp:
  docker compose run --rm -v "$PWD/../okf":/app/okf mcp python /app/okf/retrieval_test.py
"""

import json
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, "/app/mcp")
import library

ROOT = Path("/app/sharepoint")
BUNDLE = ROOT / "okf" / "bcbs239"
RULES = Path("/app/rules/bcbs239.rules.yaml")
BCBS = "regulatory/bcbs239.pdf"
EMBED = library.ollama_embedder("http://host.docker.internal:11434", "nomic-embed-text")


class Library:
    """The document folder, or only BCBS 239 from it."""

    def __init__(self, only):
        self.real, self.only = library.FolderLibrary(ROOT), only

    def items(self):
        served, held = self.real.items()
        return [i for i in served if self.only in (None, i["file"])], held

    def pages(self, item):
        return self.real.pages(item)


class Search(library.DocumentSearch):
    """The assistant's search, with BCBS 239 cut some other way if asked."""

    def __init__(self, only, parts):
        super().__init__(Library(only), EMBED, "/tmp/okf-test-index")
        self.parts = parts

    def _index(self, item):
        if item["file"] != BCBS or self.parts is None:
            return super()._index(item)
        return self.parts


def embedded(parts):
    vectors = EMBED([f"search_document: {p['text']}" for p in parts])
    return [dict(p, vector=v) for p, v in zip(parts, vectors)]


def clauses(with_title):
    parts = []
    for path in sorted(BUNDLE.glob("*-*.md")):
        _, front, body = path.read_text(encoding="utf-8").split("---\n", 2)
        title = yaml.safe_load(front)["title"]
        text = body.strip()
        parts.append({"page": 0, "text": f"{title}. {text}" if with_title else text})
    return embedded(parts)


def letters(text):
    """Letters only, so footnote numbers and line breaks do not count."""
    return re.sub(r"[^a-z]", "", text.lower())


def holds(passage, quote, share):
    """True if the passage has that share of the quote, in one piece."""
    passage, quote = letters(passage), letters(quote)
    size = max(1, int(len(quote) * share))
    return any(quote[i:i + size] in passage
               for i in range(0, len(quote) - size + 1))


def measure(search, rules):
    ranks, part_ranks, words, refused = [], [], [], 0
    for rule in rules:
        result = search.search(rule["rule"], limit=6)
        found = result.get("passages", [])
        refused += not result["found"]
        quotes = [rule["quote"]] + ([rule["also"]["quote"]] if "also" in rule else [])
        for share, into in ((1.0, ranks), (0.6, part_ranks)):
            into.append(next((n for n, p in enumerate(found, 1)
                              if any(holds(p["text"], q, share) for q in quotes)), None))
        words.append(sum(len(p["text"].split()) for p in found))
    return {"ranks": ranks, "part_ranks": part_ranks, "refused": refused,
            "words": sum(words) / len(words)}


def main():
    rules = yaml.safe_load(RULES.read_text(encoding="utf-8"))["rules"]
    pages = json.loads((BUNDLE / "pages.json").read_text(encoding="utf-8"))
    real = library.FolderLibrary(ROOT)
    bcbs = next(i for i in real.items()[0] if i["file"] == BCBS)
    ways = {
        "As today: 150-word blocks": (None, real.pages(bcbs)),
        "Control: 150-word blocks, clause reader": (
            embedded(library.passages(pages)), pages),
        "By clause": (clauses(False), None),
        "By clause, with its title": (clauses(True), None),
    }
    kept = {}
    for corpus, only in (("All four documents", None), ("BCBS 239 only", BCBS)):
        print(f"\n## {corpus}\n")
        print("| BCBS 239 cut | Whole quote in top 6 | in top 3 | first |"
              " At least 60% of quote in top 6 | Words returned |")
        print("| --- | --- | --- | --- | --- | --- |")
        for name, (parts, _) in ways.items():
            got = measure(Search(only, parts), rules)
            kept[(corpus, name)] = got
            count = lambda ranks, limit: sum(1 for r in ranks if r and r <= limit)
            print(f"| {name} | {count(got['ranks'], 6)} of {len(rules)}"
                  f" | {count(got['ranks'], 3)} | {count(got['ranks'], 1)}"
                  f" | {count(got['part_ranks'], 6)} | {got['words']:.0f} |", flush=True)
            if got["refused"]:
                print(f"({got['refused']} questions returned 'nothing matches')")

    print("\n## By rule, all four documents: position of the quoted passage\n")
    print("| Rule | Cites | " + " | ".join(ways) + " |")
    print("| --- " * (len(ways) + 2) + "|")
    for n, rule in enumerate(rules):
        where = " ".join(f"{k} {v}" for k, v in rule["where"].items())
        cells = [str(kept[("All four documents", name)]["ranks"][n] or "not found")
                 for name in ways]
        print(f"| {rule['id']} | {where} | " + " | ".join(cells) + " |")

    # could each cut have answered at all, whatever the search did?
    print("\n## Quotes that no single piece holds in full\n")
    for name, (parts, source) in ways.items():
        pieces = parts or library.passages(source)
        lost = [r["id"] for r in rules
                if not any(holds(p["text"], r["quote"], 1.0) for p in pieces)]
        print(f"- {name}: {len(lost)} {', '.join(lost)}")


if __name__ == "__main__":
    main()
