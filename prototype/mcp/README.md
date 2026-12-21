# Governance MCP server (step 1, and a first version of document search)

Ask about the Customer data product in plain English, using a model that runs on this Mac. Brief: [briefs/MCP-01-governance-mcp.md](briefs/MCP-01-governance-mcp.md).

**Trial only.** No hosted model is used and no client data is reachable. Nothing here is approved, and a local model can still get things wrong.

```
You → Open WebUI → local model (Ollama)
          ↓ tools
      MCP server → glossary, model, contract, ontology, rules (read only)
                 → approval portal: approval status (read only)
                 → document folder, standing in for SharePoint (read only)
```

## Start

You need Docker Desktop, [Ollama](https://ollama.com) with a model that can call tools, and the [approval portal](../workflow/README.md) running.

```sh
ollama pull qwen2:7b
ollama pull nomic-embed-text
python3 setup.py
docker compose up -d --build
```

Open http://127.0.0.1:3000 and sign in as `admin@local.test`. The password is `WEBUI_ADMIN_PASSWORD` in `.env`.

`setup.py` writes `.env` and creates a portal database user, `gov_mcp`, that can only read the wording, owner and status of terms, concepts, relations, rules and mappings, the check results and the source scan's counts. Run it again if the portal's database is recreated.

Stop with `docker compose down`. Chat history is kept.

## Ask

- Is the term Legal name approved, and who owns it?
- Is the field source_client.tax_id classified?
- Does a personal loan count towards a client's exposure?
- What is affected if the definition of Exposure changes?
- Which questions are still open, and who decides them?
- Is quality rule B239-05 approved?
- Which data quality checks failed in the last run?
- Which source systems hold the Tax Identification Number?

**Check for the "View Result from …" line above an answer.** It shows what the server returned. An answer without it came from the model's memory and should not be trusted.

## Tools

| Tool | Answers |
| --- | --- |
| `find_term` | Definition, owner role, status |
| `describe_field` | Term, classification, quality rule IDs |
| `get_concept` | Kinds, relations and rules, each with its status |
| `get_quality_rules` | Rules drafted from BCBS 239, by ID or field, with status, owner and last check |
| `get_lineage` | Which system feeds a field or term, where a source column goes, and whether each flow is approved |
| `get_element_sources` | Which source systems hold a critical data element, and where there are gaps ([source assessment](../assessment/README.md)) |
| `get_check_results` | Stored results of the [quality checks](../checks/README.md), and whether each counts |
| `what_is_affected` | Fields, rules, terms and concepts linked to a term (not data lineage) |
| `list_open_questions` | What is undecided, and who decides |
| `search_documents` | Passages from documents, with title, page, version and status |
| `list_documents` | Which documents can be searched |

Only what the portal shows as approved is called approved, and for concepts and relations only in the approved wording. Fields have no approval route, so they are always "proposed". If the portal is down, status is "unknown". No tool runs a check or decides a result: they report what `run_checks.py` stored.

Every tool call is written to `logs/calls.jsonl`.

## Documents

Put public or made-up documents in [../sharepoint/](../sharepoint/README.md) and list them in its register. Search combines words and meaning, using `nomic-embed-text` on this Mac. The index is kept in `index/` and rebuilt when a file changes.

**Search misses things.** Using the 22 rules drafted from BCBS 239 as questions, the quoted passage was among the six returned for 10, or 14 when only BCBS 239 was searched (measured 2026-12-20 with four documents). Splitting BCBS 239 by clause made little difference: see [../okf/results.md](../okf/results.md). Do not treat "not found", or a short answer, as proof that a document says nothing.

## Test

```sh
docker compose run --rm -e PYTHONDONTWRITEBYTECODE=1 -v "$PWD":/app/mcp:ro \
  mcp python -m unittest discover -s tests
```

Compare models (answers go to `logs/model_test_results.md`):

```sh
docker compose exec -T mcp python model_test.py qwen2:7b llama3.2:3b
```

The comparison calls Ollama directly, not Open WebUI, and scores by matching words. Read the answers before trusting a score.

## Known limits

- The MCP server has no sign-in. It listens on `127.0.0.1` only.
- Open WebUI's own tools (memory, notes, calendar) are switched off. With them on, `qwen2:7b` ignored the governance tools and said a term was approved when it was not.
- Settings in `docker-compose.yml` are applied at every start; changes made on the admin screens do not survive a restart.
- Open WebUI's licence restricts removing its branding in larger deployments. Legal has not reviewed it.
- Open WebUI is set to use no hosted service, but nothing blocks its network access.
