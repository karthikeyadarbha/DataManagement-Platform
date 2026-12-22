# Airflow (Astro project): rules change flow

**Trial.** Local only, no bank data. This folder is an [Astro](https://www.astronomer.io/docs/astro/cli/overview) project: `astro dev start` runs Airflow 3.4 in Docker containers. The flow is a DAG that calls the scripts that already do the work (`rules/changes.py` and `refresh.py`), so every step also works by hand.

```
detect_changes -> notify_stewards -> wait_for_check -> refresh
```

| Task | What it does |
| --- | --- |
| `detect_changes` | Runs `rules/changes.py`. If no source document changed, the run ends and the other tasks are skipped. |
| `notify_stewards` | Lists the changed sections and the rules that cite them, in the log and in `reports/`. Sending a mail or chat message is left to the bank. |
| `wait_for_check` | Waits up to 7 days, checking every 10 minutes, until a person has re-drafted the rules and recorded that they match the new text (`rules/changes.py --accept`). |
| `refresh` | Runs `refresh.py`: owners, quote checks, ontology build, tests, then the portal backup and load of new or reworded rules as drafts. |

New to Airflow? Start with [AIRFLOW-PRIMER.md](AIRFLOW-PRIMER.md): the concepts through this project, a hands-on tour of the web page, and interview questions.

**Airflow never approves a rule and never accepts a change.** A test fails if the DAG file contains `--accept` or `--ignore-changes`. The person who re-drafts the rules records the change themselves, and approval stays in the portal. The DAG runs once a day at 07:00 in the configured time zone (a check takes seconds), one run at a time, so a run waiting for a person stops a second one from starting. It starts **paused**: unpause it in the web page when you want it to run.

## Run it

You need Docker Desktop and the [Astro CLI](https://www.astronomer.io/docs/astro/cli/install-cli) (`brew install astro`).

```sh
cd prototype/orchestration
./astro.sh start      # builds the image the first time (a few minutes)
./astro.sh stop       # stops it; the run history is kept
./astro.sh logs       # any other `astro dev` command works the same way
```

Open http://127.0.0.1:8088 and sign in as `admin` with password `admin` (Astro's local default; it listens on `127.0.0.1` only). The port is 8088 because the portal uses 8080. Always use `./astro.sh`, not `astro dev` directly: it sets `PROTOTYPE_DIR`, which the container needs.

## How the container reaches the scripts

The scripts need things a plain Airflow image does not have, so the project adds them:

| Need | How |
| --- | --- |
| The repository files | `docker-compose.override.yml` mounts `prototype/` into the scheduler **at the same path it has on the Mac**. `refresh.py` runs `docker compose` against Docker Desktop, which resolves paths on the Mac. |
| Docker, for the portal backup and load | The Dockerfile adds the Docker command line and the compose plugin. The override mounts Docker's socket and runs the scheduler as root, so the container can reach it. Local trial only: that is broad access to your Docker. |
| `pdftotext` | `packages.txt` (`poppler-utils`) |
| PyYAML and rdflib | `requirements.txt` |
| Settings | `.env` (git-ignored, passed into the containers): `RULES_FLOW_SCHEDULE=0 7 * * *` (a cron line; `manual` means only when triggered), `RULES_FLOW_TIMEZONE=Asia/Kolkata` (the zone the cron line is read in; the default is UTC), `CHECK_EVERY_SECONDS=600`, `REFRESH_PYTHON=python`, `PROTOTYPE_PYTHON=python` |

If you recreate `.env`, those five lines are all it needs. After any change, run `./astro.sh restart`.

## Checks

```sh
.venv/bin/python -m unittest discover -s tests   # the DAG loads and has the right shape (own venv, see below)
./astro.sh parse                                  # Astro's own import check, inside the image
```

`.venv` (Airflow 3.4.1 and PyYAML) is only for the editor and these tests; `pyrightconfig.json` at the repository root points the editor at it.

Tried on 2026-12-22 in the Astro containers: with no change the run ended after `detect_changes`; with a changed section it listed the rule to re-check and waited; after the baseline was restored, `refresh` ran every step, including the portal ("already up to date"), and succeeded.

## What is not done

- **No automatic re-drafting.** The model's redraft of the cited rules is still a prompt; Airflow waits for it.
- **No notification channel.** The steward message is a log line and a file.
- **SharePoint is not read.** The scripts read the local `sharepoint/` folder. At the bank, a first task would copy or mount the SharePoint Server folder.
- **Not for deployment as is.** The root scheduler and Docker socket are for this laptop. A bank deployment would run the tasks on a worker set up the same way, without those.
