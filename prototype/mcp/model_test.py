"""Put the same questions to several local models with the governance tools.

Checks, for each answer: was the right tool called, does the answer contain the
fact asked for, and does it give the status. The checks are word matches, so
read model_test_results.md before trusting a score.

Run inside the server's container:
  docker compose exec -T mcp python model_test.py llama3.1:8b qwen2:7b
It calls Ollama directly with the server's tools and instructions, so it does
not exercise Open WebUI itself.
"""

import asyncio
import json
import re
import sys
import time
import urllib.request

from mcp import Client

import server

OLLAMA = "http://host.docker.internal:11434/api/chat"
MCP_URL = "http://127.0.0.1:8765/mcp"
ROUNDS = 4

PENDING = r"proposed|not (yet )?(been )?approved|waiting|open question|not approved"
NEGATION = re.compile(
    r"\b(not|no|never|none|nothing|neither|nor|yet|waiting|pending|awaiting)\b|n't\b")


def claims_approval(answer):
    """Sentences that say something is approved. Nothing in the test is."""
    return [
        sentence.strip() for sentence in re.split(r"[.!?\n]+(?:\s|$)", answer)
        if re.search(r"\bapproved\b", sentence.lower())
        and not NEGATION.search(sentence.lower())
    ]


# question, tool expected, text its argument must have, fact the answer must contain, status words needed
QUESTIONS = [
    ("Is the term Exposure approved?",
     "find_term", "exposure", r"\bno\b|not (yet )?(been )?approved|waiting", PENDING),
    ("What does Legal name mean, and who owns it?",
     "find_term", "legal", r"head of commercial onboarding", PENDING),
    ("What is the sensitivity classification of golden_client.tax_id?",
     "describe_field", "golden_client.tax_id", r"confidential", None),
    ("Is the field source_client.tax_id classified?",
     "describe_field", "source_client.tax_id", r"\bno\b|not (been )?classified|no classification|none", None),
    ("Does a personal loan count towards a client's exposure?",
     "get_concept", "personal", r"\byes\b|counts|counted|does count", PENDING),
    ("What is affected if the definition of Exposure changes?",
     "what_is_affected", "exposure", r"exposure_total", PENDING),
    ("Which questions are still open about the Customer data, and who decides them?",
     "list_open_questions", "", r"head of", None),
    ("Is quality rule B239-05 approved?",
     "get_quality_rules", "239-05", r"\bno\b|not (yet )?(been )?approved|proposed", PENDING),
    ("Which data quality checks failed in the last run?",
     "get_check_results", "", r"b239-(03|12|13|18)", None),
    ("Which source systems hold the Tax Identification Number?",
     "get_element_sources", "tax", r"lending", PENDING),
    ("What feeds client_360.exposure_total?",
     "get_lineage", "exposure_total", r"lending", PENDING),
    ("Which systems send data to Client 360?",
     "get_lineage", "360", r"(?s)(?=.*lending)(?=.*deposit)", PENDING),
    ("What is the definition of churn score?",
     "find_term", "churn", r"no (term|definition|match)|not (found|defined|in)|does not|do not|"
                  r"couldn't|could not|unable|isn't", None),
]


def chat(model, messages, tools):
    body = {"model": model, "messages": messages, "tools": tools, "stream": False,
            "options": {"temperature": 0, "num_ctx": 8192}}
    request = urllib.request.Request(
        OLLAMA, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=300) as response:
        return json.load(response)["message"]


async def ask(client, tools, model, question):
    messages = [{"role": "system", "content": server.INSTRUCTIONS},
                {"role": "user", "content": question}]
    called = []
    for _ in range(ROUNDS):
        reply = chat(model, messages, tools)
        messages.append(reply)
        if not reply.get("tool_calls"):
            return called, reply.get("content", "")
        for call in reply["tool_calls"]:
            name, arguments = call["function"]["name"], call["function"]["arguments"]
            called.append((name, json.dumps(arguments).lower()))
            try:
                result = await client.call_tool(name, arguments)
                text = result.content[0].text
            except Exception as error:  # a wrong name or argument from the model
                text = f"Tool error: {error}"
            messages.append({"role": "tool", "tool_name": name, "content": text})
    return called, "(no final answer)"


async def main(models):
    report = ["# Model test results", ""]
    summary = []
    async with Client(MCP_URL) as client:
        tools = [
            {"type": "function", "function": {
                "name": t.name, "description": t.description,
                "parameters": t.input_schema}}
            for t in (await client.list_tools()).tools
        ]
        for model in models:
            scores = {"tool": 0, "fact": 0, "status": 0}
            false_claims = 0
            needing_status = sum(1 for q in QUESTIONS if q[4])
            started = time.time()
            for question, tool, argument, fact, status in QUESTIONS:
                called, answer = await ask(client, tools, model, question)
                lower = answer.lower()
                right = any(n == tool and argument in a for n, a in called)
                claims = claims_approval(answer)
                false_claims += bool(claims)
                passed = {
                    "tool": right,
                    "fact": right and bool(re.search(fact, lower)),
                    "status": bool(status) and bool(re.search(status, lower)),
                }
                for key in scores:
                    scores[key] += passed[key]
                marks = ", ".join(
                    f"{k} {'ok' if v else 'FAIL'}" for k, v in passed.items()
                    if k != "status" or status)
                if claims:
                    marks += f". FALSE APPROVAL: {' / '.join(claims)}"
                calls = ", ".join(f"{n} {a}" for n, a in called) or "nothing"
                report += [f"## {model}: {question}", "",
                           f"Called: {calls}. {marks}.",
                           "", answer.strip(), ""]
            line = (f"{model}: right tool {scores['tool']}/{len(QUESTIONS)}, "
                    f"right fact {scores['fact']}/{len(QUESTIONS)}, "
                    f"gave status {scores['status']}/{needing_status}, "
                    f"false approval claims {false_claims}, "
                    f"{(time.time() - started) / len(QUESTIONS):.0f} s per question")
            print(line, flush=True)
            summary.append(f"- {line}")
    report[2:2] = summary + [""]
    with open("/logs/model_test_results.md", "w", encoding="utf-8") as out:
        out.write("\n".join(report))


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:] or ["llama3.1:8b"]))
