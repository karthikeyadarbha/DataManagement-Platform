# Start-up guide: running the whole platform locally

**Trial only.** Everything here runs on this Mac, listens on `127.0.0.1` only and holds made-up data. Each part's own README has the detail; this page gives the order and what depends on what.

## What runs

| Part | Address | Started with | Needs |
| --- | --- | --- | --- |
| **Portal** (review and approval) | http://127.0.0.1:8080 (database 127.0.0.1:5434) | `docker compose up -d` in `prototype/workflow` | Docker Desktop |
| **Assistant**: MCP server | 127.0.0.1:8765 | `docker compose up -d` in `prototype/mcp` | Docker Desktop, portal, Ollama |
| **Assistant**: chat page (Open WebUI) | http://127.0.0.1:3000 | same command as the MCP server | Docker Desktop, Ollama |
| **Ollama** (local model) | 127.0.0.1:11434 | the Ollama app | models pulled once |
| **Airflow** (optional, rules change flow; an Astro project) | http://127.0.0.1:8088 (`admin` / `admin`) | `./astro.sh start` in `prototype/orchestration` | Docker Desktop, Astro CLI, portal |
| Spike database (optional, synthetic client data) | 127.0.0.1:5433 | see [spike/README.md](spike/README.md) | Docker Desktop |

The assistant reads the portal's approval status, so start the portal first. The portal runs without the assistant or Airflow.

## First time only

1. **Install:** Docker Desktop, [Ollama](https://ollama.com), and `pdftotext` (`brew install poppler`, used to read the source PDFs).
2. **Portal passwords and users:** follow steps 3 and 5 of [workflow/README.md](workflow/README.md) (creates `.env` and the made-up users).
3. **Python environments** (for the scripts and tests, not for the portal itself):
   ```sh
   cd prototype/workflow && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   cd ../ontology && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   ```
4. **Assistant:** `ollama pull qwen2:7b` and `ollama pull nomic-embed-text`, then in `prototype/mcp` run `python3 setup.py` once the portal is up.
5. **Airflow (only if you want it):** `brew install astro`, then see [orchestration/README.md](orchestration/README.md). The first `./astro.sh start` builds an image, which takes a few minutes.

## Every day

Run these in order. Each command is safe to repeat.

```sh
open -a Docker                                   # 1. Docker Desktop; wait until `docker info` answers
cd prototype/workflow && docker compose up -d    # 2. portal
open -a Ollama                                   # 3. local model (skip if you do not use the assistant)
cd ../mcp && docker compose up -d                # 4. assistant
cd ../orchestration && ./astro.sh start          # 5. Airflow, only if wanted (it starts paused: unpause the DAG in its page)
```

Add `--build` to a `docker compose up -d` when that part's **code** has changed: a portal page or `portal.py` in `workflow`, any `.py` file in `mcp`. The code is baked into the image, and `docker compose restart` does **not** pick it up. Rule, contract and glossary file changes need no rebuild: see "After you change rules" below.

## Check that it is up

```sh
cd prototype/workflow && docker compose ps       # db, web, backup: running
cd ../mcp && docker compose ps                   # mcp, webui, webui-db: running (not "restarting")
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8080/login    # 200
ollama list                                      # the two models
```

If the portal page does not load, see "If something goes wrong" in [workflow/README.md](workflow/README.md).

## After you change rules or documents

```sh
workflow/.venv/bin/python rules/changes.py       # if a source document changed: which rules to re-check
workflow/.venv/bin/python refresh.py             # owners, quote checks, ontology, tests, backup, drafts into the portal
```

Run both from `prototype/`. `refresh.py` skips the portal step if Docker or the portal is not running, and it never approves anything. Details: [rules/README.md](rules/README.md). The assistant and the portal's Quality page pick up the changed files by themselves.

Airflow, if running and the DAG is unpaused, does the same check once a day at 07:00, and waits for a person to re-check the rules before it calls `refresh.py`.

## Stop

```sh
cd prototype/orchestration && ./astro.sh stop    # Airflow, if it is running
cd ../mcp && docker compose down                 # assistant; chat history is kept
cd ../workflow && docker compose down            # portal; the data is kept
```

**Never add `-v` to `docker compose down` on the portal.** It deletes the database and every approval. Backups are written to `workflow/backups/` only while the portal is running.

## Things that share this machine

Other containers (`bank_*`, `spike-db`) belong to other projects. This platform's are in the compose projects `portal` and `govmcp`. Ports used: 8080, 5434, 8765, 3000, 8088 (and 5433 for the spike). Airflow's own database is on 5435 (5432 belongs to another project).

## Sharing the portal when this Mac is off

See [deploy/README.md](deploy/README.md): the portal on a rented server, reached by its IP address, with named accounts.
