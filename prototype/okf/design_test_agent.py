"""TEST: does an agent get the right text more often from clause pieces?

Twelve questions on BCBS 239, half by paragraph number and half in plain words,
put to two local models with two sets of tools:
  as today  search_documents over 150-word blocks
  clauses   search_documents over clause pieces, and get_clause
"Delivered" means the tool results given to the model held the paragraph.

Run after design_test_documents.py, inside the assistant's container:
  docker compose run --rm -v "$PWD/../okf":/app/okf mcp python /app/okf/design_test_agent.py
"""

import json
import re
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, "/app/mcp")
sys.path.insert(0, "/app/okf")
import library
from retrieval_test import BCBS, EMBED, ROOT, Library, embedded

MODELS = ("llama3.1:8b", "qwen2:7b")
SYSTEM = ("You answer questions about the bank's documents. Use the tools, and answer"
          " only from what they return. If they do not show the answer, say so. Keep"
          " the answer under 80 words.")
QUESTIONS = [  # (paragraph that answers it, question)
    (25, "What does paragraph 25 of BCBS 239 require?"),
    (36, "What does paragraph 36 of BCBS 239 require?"),
    (40, "What does paragraph 40 of BCBS 239 say?"),
    (53, "What does paragraph 53 of BCBS 239 require?"),
    (70, "What does paragraph 70 of BCBS 239 say?"),
    (72, "What does paragraph 72 of BCBS 239 require?"),
    (27, "What should senior management do about data quality risks, including"
         " work that is outsourced?"),
    (29, "Does someone independent have to check that risk data and reporting work"
         " as intended?"),
    (43, "What is expected when some of the risk data is missing?"),
    (50, "Must we be able to cut the figures by country or industry for a given date?"),
    (56, "How accurate does a risk figure need to be? Is there an idea like"
         " materiality?"),
    (67, "Do we need a list of the risk data items that we report on?"),
]


def schema(name, description, **properties):
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": properties,
                       "required": list(properties)}}}


SEARCH = schema("search_documents", "Search the bank's documents for passages.",
                query={"type": "string"})
GET = schema("get_clause", "Get one numbered paragraph of BCBS 239, in full.",
             number={"type": "integer"})


class Clauses(library.DocumentSearch):
    def __init__(self, pieces):
        super().__init__(Library(None), EMBED, "/tmp/design-test-index")
        self.parts = {name: embedded([{"page": 0, "text": p["text"]} for p in found])
                      for name, found in pieces.items()}

    def _index(self, item):
        return self.parts.get(item["file"]) or super()._index(item)


def chat(model, messages, tools):
    body = {"model": model, "messages": messages, "tools": tools, "stream": False,
            "options": {"temperature": 0, "num_ctx": 8192}}
    request = urllib.request.Request(
        "http://host.docker.internal:11434/api/chat", json.dumps(body).encode(),
        {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=300) as response:
        return json.load(response)["message"]


def shingles(text, size=5):
    words = re.findall(r"[a-z]+", text.lower())
    return {tuple(words[i:i + size]) for i in range(max(len(words) - size + 1, 1))}


def ask(model, question, search, tools, paragraphs):
    messages = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": question}]
    seen, called = [], []
    for _ in range(3):
        reply = chat(model, messages, tools)
        messages.append(reply)
        if not reply.get("tool_calls"):
            return seen, called, reply.get("content", "")
        for call in reply["tool_calls"]:
            name, args = call["function"]["name"], call["function"]["arguments"]
            called.append(f"{name} {json.dumps(args)}")
            result = "No such tool or argument."
            if name == "search_documents" and args.get("query"):
                found = search.search(str(args["query"]))
                seen += [p["text"] for p in found.get("passages", [])]
                result = json.dumps(found)
            elif name == "get_clause" and GET in tools:
                number = re.sub(r"\D", "", str(args.get("number", "")))
                text = paragraphs.get(int(number)) if number else None
                if text:
                    seen.append(text)
                result = text or "No paragraph with that number."
            messages.append({"role": "tool", "tool_name": name, "content": result})
    return seen, called, "(no final answer)"


def main():
    pieces = json.loads((ROOT / "okf" / "pieces.json").read_text(encoding="utf-8"))
    paragraphs = {p["number"]: p["text"] for p in pieces[BCBS] if p["number"]}
    ways = {
        "As today": (library.DocumentSearch(Library(None), EMBED,
                                            "/tmp/design-test-index"), [SEARCH]),
        "Clauses": (Clauses(pieces), [SEARCH, GET]),
    }
    rows, detail = [], []
    for model in MODELS:
        for way, (search, tools) in ways.items():
            delivered, words, started = [], 0, time.time()
            for number, question in QUESTIONS:
                seen, called, answer = ask(model, question, search, tools, paragraphs)
                wanted = shingles(paragraphs[number])
                share = len(wanted & shingles(" ".join(seen))) / len(wanted)
                delivered.append(share >= 0.8)
                words += sum(len(t.split()) for t in seen)
                detail.append(
                    f"### {model} | {way} | paragraph {number} |"
                    f" {'delivered' if share >= 0.8 else f'{share:.0%} of it'}\n"
                    f"{question}\nCalled: {'; '.join(called) or 'nothing'}\n"
                    f"Answer: {' '.join(answer.split())[:450]}\n")
            count = len(QUESTIONS)
            rows.append(f"| {model} | {way} | {sum(delivered[:6])} of 6 |"
                        f" {sum(delivered[6:])} of 6 | {words / count:.0f} |"
                        f" {(time.time() - started) / count:.0f} |")
            print(rows[-1], file=sys.stderr, flush=True)
    print("## 3: what reached the model\n")
    print("| Model | Tools | By number | In plain words | Words read per question |"
          " Seconds per question |")
    print("| --- | --- | --- | --- | --- | --- |")
    print("\n".join(rows))
    print("\n## Every answer\n")
    print("\n".join(detail))


if __name__ == "__main__":
    main()
