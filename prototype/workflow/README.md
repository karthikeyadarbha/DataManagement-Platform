# Data governance portal (trial, local)

Review and approve glossary terms in a web browser. Reviews, decisions and history live in the portal's database. No user needs Git. The design is in [briefs/WORKFLOW-01-approvals.md](briefs/WORKFLOW-01-approvals.md).

**Trial only.** The sign-in is a stand-in, approvals are not audit evidence, and no bank data may be loaded.

## Start it

Docker Desktop must be running. From this folder (`prototype/workflow`):

```sh
cp .env.example .env    # first time only; then set the four values
docker compose up -d --build
docker compose run --rm init python manage.py demo-users    # first time only
```

Open http://127.0.0.1:8080. Stop with `docker compose down`, which keeps the data. **Adding `-v` deletes every approval.**

## Sign in

The made-up users all use the `DEMO_PASSWORD` value in `.env`.

| User | Can |
| --- | --- |
| `viewer` | Read |
| `steward` | Comment and propose changes |
| `approver-client`, `-coverage`, `-lending`, `-deposits`, `-trade`, `-reference`, `-data` | Decide terms in that area |

A real user: `docker compose run --rm init python manage.py add-user NAME --role steward`. Approvers also need `--owner "Head of deposits"`.

## Try the flow

1. Sign in as `steward`, open **Legal name**, change the definition, give a reason and submit.
2. Sign out, sign in as `approver-client`, open **My queue** and decide.
3. Open **Log** to see both steps.

## Backups

The database is the only record. A dump is written to `backups/` at start and every 24 hours **while the portal is running**. The dumps sit on the same machine and contain password hashes. To restore into an empty portal:

```sh
docker compose down -v && docker compose up -d db
docker compose exec -T db psql -U workflow_owner -d postgres -c "DROP DATABASE workflow" -c "CREATE DATABASE workflow"
docker compose exec -T db psql -U workflow_owner -d workflow < backups/FILE.sql
docker compose up -d
```

`down -v` deletes the current data, so take a fresh dump first. The restore prints `role "workflow_app" does not exist` errors. They are expected: the last command recreates that user and its permissions.

## Export for developers

One way only. Nothing in the portal waits for it.

```sh
docker compose run --rm -T init python manage.py export > ../model/customer.glossary.yaml
```

Then redraw `glossary.md` with `model_tool.py --write` (see the model README).

## Tests

With the portal running:

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt    # first time only
set -a; source .env; set +a
.venv/bin/python -m unittest discover -s tests
```

They use a separate `workflow_test` database, so your approvals are untouched.

## Not built

Quality rule approvals, single sign-on, reminders, escalation, tamper-proof audit, sign-in rate limiting, hosting and HTTPS.
