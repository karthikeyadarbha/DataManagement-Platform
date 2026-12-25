# Data governance portal (trial, local)

Review and approve glossary terms in a web browser. Reviews, decisions and history live in the portal's database. No user needs Git. The design is in [briefs/WORKFLOW-01-approvals.md](briefs/WORKFLOW-01-approvals.md).

**Trial only.** The sign-in is a stand-in, approvals are not audit evidence, and no bank data may be loaded.

## Get it running

To start the portal together with the assistant and Airflow, in order, see [../STARTUP.md](../STARTUP.md).

### What you need

| Need | Notes |
| --- | --- |
| Docker Desktop (Mac) | The only dependency. It runs the database, the web app and the backups. Python is needed only for the tests. |
| Internet, first time | To download the database and Python images |
| Free ports 8080 and 5434 | 8080 is the web page, 5434 the database |

You don't need the spike's database, and the two can run side by side.

### 1. Start Docker Desktop

```sh
open -a Docker
docker info --format 'Docker {{.ServerVersion}} is running'
```

If the second command fails, wait a few seconds and run it again.

### 2. Go to the portal folder

From the repository root. All later commands run from here.

```sh
cd prototype/workflow
```

### 3. Create the passwords file (first time only)

This writes random values to `.env`, which Git ignores. It keeps an existing file.

```sh
if [ -f .env ]; then echo ".env exists, keeping it"; else (umask 077; cat > .env <<EOF
OWNER_DB_PASSWORD=$(openssl rand -hex 24)
APP_DB_PASSWORD=$(openssl rand -hex 24)
SECRET_KEY=$(openssl rand -hex 48)
DEMO_PASSWORD=$(openssl rand -hex 8)
EOF
); fi
```

The database takes its password from this file on the first start. Changing `OWNER_DB_PASSWORD` later, or deleting `.env`, locks the portal out of its own data.

### 4. Start the portal

```sh
docker compose up -d --build
```

This starts the database, creates the tables, loads the glossary, then starts the web app and the backup job. The first run takes longer while images download.

### 5. Create the made-up users (first time only)

```sh
docker compose run --rm init python manage.py demo-users
```

### 6. Check and open it

```sh
docker compose ps -a
```

`db`, `web` and `backup` should be running, and `init` should show `Exited (0)`. Then copy the password and open the page:

```sh
grep '^DEMO_PASSWORD=' .env | cut -d= -f2- | tr -d '\n' | pbcopy
open http://127.0.0.1:8080
```

Sign in as `steward` and paste the password.

## Every day after

| To | Run, from `prototype/workflow` |
| --- | --- |
| Start | `docker compose up -d` |
| Start after the code has changed | `docker compose up -d --build` |
| Stop, keeping the data | `docker compose down` |
| Watch the web app's messages | `docker compose logs -f web` |

**Adding `-v` to `down` deletes every approval.**

## If something goes wrong

| What you see | What to do |
| --- | --- |
| `Cannot connect to the Docker daemon` | Start Docker Desktop (step 1) |
| `port is already allocated` | Something else uses 8080 or 5434. Find it with `lsof -nP -iTCP:8080 -sTCP:LISTEN` |
| `set it in .env` | Create `.env` (step 3), and run from `prototype/workflow` |
| The page doesn't load | `docker compose ps -a`, then `docker compose logs init web` |
| `password authentication failed for user "workflow_owner"` | `.env` changed after the first start. Put the old value back. |
| `The user name or password is wrong` | Use this folder's `.env`, not the spike's. `docker compose logs web` shows whether the user exists. |
| `The form expired` | Reload the page, in Safari or Chrome |

## Users

The made-up users all use the `DEMO_PASSWORD` value in `.env`. To change it, edit the value (12 characters or more) and run step 5 again.

| User | Can |
| --- | --- |
| `viewer` | Read |
| `steward` | Comment and propose changes |
| `approver-client`, `-lending`, `-deposits`, `-trade`, `-reference`, `-data` | Decide the product's own terms in that area |
| `approver-client-ops`, `-onboarding`, `-credit`, `-chief-credit`, `-crime`, `-private`, `-wealth`, `-sales-ops`, `-collateral`, `-product`, `-cash`, `-compliance`, `-privacy` | Decide terms owned by that division register role |

A real user: `docker compose run --rm init python manage.py add-user NAME --role steward`. Approvers also need `--owner "Head of deposits"`.

## Try the flow

1. Sign in as `steward`, open **Legal name**, change the definition, give a reason and submit.
2. Sign out, sign in as `approver-onboarding`, open **My queue** and decide.
3. Open **Log** to see both steps.

## Review concepts, relations and rules

**Review** lists 46 items a model drafted, besides the source mappings: the ontology's concepts, relations and rules, and the rules drafted from BCBS 239. None is approved.

1. Sign in as `steward`, open an item from **My queue** and read the evidence. Correct the wording or owner role if needed, then **Send to owner**, or reject the draft.
2. Sign in as the owner's approver, for example `approver-lending`, and approve, return or reject it.

- A draft cannot be approved until a steward has sent it. The model's account, `model-drafter`, cannot sign in.
- Approved wording stays in force until a new wording is approved. A rejected wording is not drafted again.
- Concepts and relations that depend on an open question need its answer first.
- Correcting the wording changes what is approved, not the ontology or rules files. Update those files to match.
- Approving a rule does not run it. Eight rules have a check, run with [../checks/](../checks/README.md); **Check results** shows the last result of each.

Proposed owner roles are in [../model/customer.owners.yaml](../model/customer.owners.yaml). No one has confirmed them. Send new or changed drafts to the portal with the `sync` command below.

**Check results** also lists data quality incidents. A check that counts opens one incident per attribute that breaches its rule (never a second while one is open). A person closes it, with a note, through `docker compose run --rm init python manage.py close-incident NUMBER --by NAME --note "why"`, and the closing is logged.

## Sources

**Sources** shows the source register, what the last scan of each system found, and which critical data element each column is drafted or approved to hold. Run the scan and the drafting from [../assessment/](../assessment/README.md). Mappings are reviewed under **Review**, like concepts and rules. **Critical data elements** has one page for each of the 25 elements: its definition and owner, which systems hold it (approved mappings only), where it goes, and how its quality is tested, with the latest check results. It reads what the portal already keeps and holds nothing of its own, and it replaced the Gap report page. **Lineage** shows which system feeds which, and links each business term to its element's page. **Quality** sets every published attribute against the six quality dimensions: what the drafted rules ask of it, and which check tests it (see [../rules/quality-strategy.md](../rules/quality-strategy.md)). Flows are declared in the register, then checked by a steward and approved by the sending system's owner under **Review**.

## Backups

The database is the only record. A dump is written to `backups/` at start and every 24 hours **while the portal is running**. The dumps sit on the same machine and contain password hashes. To restore into an empty portal:

```sh
docker compose down -v && docker compose up -d db
docker compose exec -T db psql -U workflow_owner -d postgres -c "DROP DATABASE workflow" -c "CREATE DATABASE workflow"
docker compose exec -T db psql -U workflow_owner -d workflow < backups/FILE.sql
docker compose up -d
```

`down -v` deletes the current data, so take a fresh dump first. The restore prints `role "workflow_app" does not exist` errors. They are expected: the last command recreates that user and its permissions.

## Bring the portal up to changed files

`init` loads the glossary only once. After the file changes:

```sh
docker compose build init web
docker compose run --rm init python manage.py sync
```

It also sends new and reworded concepts, relations and rules to the review. For the glossary, it adds new terms and updates unapproved ones. Approved terms, comments, proposals and answered questions are left alone, and every change is logged. A proposal made against old text can then only be returned or rejected.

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
