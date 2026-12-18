# Spike task list

Status: throwaway spike, so we get code that runs. It is not the prototype. The design freeze (Gate A) is still open, so nothing built here binds the design.

Scope: the Customer product, commercial clients only, plus their personal or home loans (decision D17, option B). Synthetic data only. Exact Tax ID matching only. Database: PostgreSQL 16, local, in Docker.

## Tasks, in order

| ID | Task | Verdict | Depends on | Brief | Output |
| --- | --- | --- | --- | --- | --- |
| SPIKE-00 | Local PostgreSQL environment | Needed | None | `SPIKE-00-environment.md` | Database running in Docker, schema file, connection module |
| SPIKE-01 | Synthetic source generator | Needed | None | `SPIKE-01-generator.md` | Four CSV files and a manifest of planted defects |
| SPIKE-02 | Exact Tax ID load into PostgreSQL | Needed | SPIKE-00, SPIKE-01 | `SPIKE-02-load.md` | Golden clients, a crosswalk and client totals in the database |
| SPIKE-03 | Check report and one-command run | Needed | SPIKE-02 | `SPIKE-03-check.md` | Seven pass or fail checks, and a runner that does all three steps |

SPIKE-00 and SPIKE-01 do not depend on each other, so either can be built first. SPIKE-00 must be running before SPIKE-02 and SPIKE-03 are run.

## Folder layout when all four are built

```
prototype/spike/
  docker-compose.yml        SPIKE-00
  .env.example              SPIKE-00 (copy to .env; .env is never committed)
  .gitignore                SPIKE-00
  requirements.txt          SPIKE-00
  sql/schema.sql            SPIKE-00
  db.py                     SPIKE-00
  generate_sources.py       SPIKE-01
  load_exact.py             SPIKE-02
  check_load.py             SPIKE-03
  run_spike.py              SPIKE-03
  README.md                 SPIKE-01
  briefs/                   this index and the four briefs
  tests/
    test_db.py                  SPIKE-00
    test_generate_sources.py    SPIKE-01
    test_load_exact.py          SPIKE-02
    test_check_load.py          SPIKE-03
```

## Setup (once)

1. Install Docker Desktop for Mac and start it.
2. Open Terminal at the repository root and run `python3 --version`. You need Python 3.11 or later.
3. Follow SPIKE-00, section 6. It sets up the database, the Python environment and the settings.

## Choices made for the spike (please confirm)

- **PostgreSQL 16, local, in Docker.** It is the production database engine (D8), configured the same way: pinned version, settings from environment variables, and a schema file that defines the tables. It runs on your Mac only, bound to localhost.
- **One dependency: `psycopg` version 3.** It is the driver for PostgreSQL. The generator still uses the standard library only.
- **Secrets stay out of Git.** The password lives in `prototype/spike/.env`, which is git-ignored.
- **The schema is recreated on every load.** That is enough for a spike. Production will need migration tooling, which is not built yet.
- **Amounts stay in their own currency.** There is no conversion, because the FX source is still open (D12).
- **Exact Tax ID matching only.** The other match passes come later (D4).
- **Checks report, they do not block.** Load blocking comes later.
- **Personal loans link by Tax ID.** This is the placeholder from D17, pending the data owners.
- **Trade rows are not matched.** The trade data has no Tax ID.

## Not in the spike, with verdicts

| Item | Verdict | Why |
| --- | --- | --- |
| Full production-like replica (Airflow, dbt, OpenMetadata, storefront, VM) | Premature now | It needs the design frozen at Gate A. It is several days of setup before any data work. Plan it for Stage 2. |
| Schema migration tooling | Premature | The spike recreates its tables. Migrations matter once real data stays in the database. |
| Separate database roles and permissions | Later (C14) | The spike user owns its database. Roles come with the access design. |
| Probabilistic or name matching (Splink) | Not needed for the trial | Rules first; the other passes come later |
| Load blocking and steward tickets | Premature | The spike reports only |
| Lineage events | Needed for the prototype, not the spike | No catalog yet |
| Storefront | Needed later, for the trace test | Not needed to prove the data path |
| Rule workflow, minimal or full | Minimal needed for the trial; full at Stage 3 | The spike has no workflow; see the solution architecture |
| Catalog (OpenMetadata) | Decided by the Stage 2a spike | Not part of this spike |
| Certification and AI gate | Later | Depends on the load and checks working first |
| Real bank data | Never in the spike | Synthetic only |

## Coding routine for each task

1. Open the task's brief and copy the prompt for one file into your coding tool.
2. Save the file under the name the brief gives.
3. Run the unit tests the brief lists.
4. If a test fails, paste the error back to me. I'll review the code and the diff with you.
5. Do not commit anything until we have reviewed it together.
