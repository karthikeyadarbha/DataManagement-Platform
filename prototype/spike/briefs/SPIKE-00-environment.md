# SPIKE-00: Local PostgreSQL environment

Status: for the developer. Throwaway spike. Build this before SPIKE-02 and SPIKE-03, because both write to and read from this database.

## 1. Task

Set up a local PostgreSQL 16 database in Docker, configured the way the production store will be configured. The version is pinned, secrets come from environment variables and not from files in Git, and one schema file is the single source of table definitions. Add one Python module that connects to the database.

## 2. Goal and developer notes

**Goal.** Every later task uses the same database, the same schema and the same connection code. The first task to run against it is this one, so errors in host, port, password or driver show up here.

**Notes**

- **Local only.** The database listens on `127.0.0.1` only. It holds synthetic data only. Real bank data is never loaded here.
- **Pinned image.** Use `postgres:16`. At Gate A the team pins the exact minor version. Until then, check the version with the command in step 8 of section 6.
- **Secrets.** The password lives only in `prototype/spike/.env`, which is git-ignored. `.env.example` is committed and holds placeholders only. The Python code reads settings from environment variables and never from a file.
- **One dependency.** `psycopg` version 3 (binary package) is the only dependency in the spike. It is for the database tasks only. The generator stays standard-library only.
- **One schema file.** `sql/schema.sql` is the single source of table definitions. The loader runs it on every load, so no migration tool is needed in the spike.
- **Deliberate simplification.** The spike user owns the database, to keep setup simple. Production will use separate roles, as the design (C14) sets out.

## 3. Files to change and what to do in each

**A. `prototype/spike/docker-compose.yml` (new)**

- One service, named `db`.
- Image `postgres:16`. Restart policy `unless-stopped`.
- Environment:
  - `POSTGRES_USER` from `${SPIKE_DB_USER:-spike}`;
  - `POSTGRES_PASSWORD` from `${SPIKE_DB_PASSWORD:?set SPIKE_DB_PASSWORD in .env}`, so Compose refuses to start if it is missing;
  - `POSTGRES_DB` from `${SPIKE_DB_NAME:-spike}`.
- Ports: `"127.0.0.1:5433:5432"`.
- Volume: named volume `spike_pgdata` mounted at `/var/lib/postgresql/data`.
- Healthcheck: `pg_isready -U ${SPIKE_DB_USER:-spike} -d ${SPIKE_DB_NAME:-spike}`, every 5 seconds, 10 retries.
- Top-level `volumes:` declares `spike_pgdata`.
- Do not add a `version:` line. Compose v2 does not need it.

**B. `prototype/spike/.env.example` (new)**

Five lines, all placeholders:

```
SPIKE_DB_USER=spike
SPIKE_DB_PASSWORD=replace-with-a-local-password
SPIKE_DB_NAME=spike
SPIKE_DB_HOST=127.0.0.1
SPIKE_DB_PORT=5433
```

**C. `prototype/spike/.gitignore` (new)**

Three lines: `.env`, `.venv/`, `__pycache__/`.

**D. `prototype/spike/requirements.txt` (new)**

One line: `psycopg[binary]>=3.2,<4`

**E. `prototype/spike/sql/schema.sql` (new)**

Use this SQL exactly:

```sql
-- Spike schema (throwaway). The loader drops and recreates these tables on every run.
DROP TABLE IF EXISTS client_360;
DROP TABLE IF EXISTS client_crosswalk;
DROP TABLE IF EXISTS golden_client;

CREATE TABLE golden_client (
  golden_id TEXT PRIMARY KEY,
  tax_id TEXT NOT NULL UNIQUE,
  legal_name TEXT,
  country TEXT
);

CREATE TABLE client_crosswalk (
  source TEXT NOT NULL,        -- reference, lending, deposits or trade
  record_id TEXT NOT NULL,     -- reference_id, lending_id, account_id or trade_id
  golden_id TEXT REFERENCES golden_client (golden_id),  -- NULL when unmatched
  match_reason TEXT NOT NULL,  -- exact_tax_id, blank_tax_id, no_tax_id_in_source, no_reference_match
  PRIMARY KEY (source, record_id)
);

CREATE TABLE client_360 (
  golden_id TEXT NOT NULL REFERENCES golden_client (golden_id),
  currency TEXT NOT NULL,
  exposure_total BIGINT NOT NULL,       -- sum of lending exposure_amount, personal loans included
  deposit_total BIGINT NOT NULL,        -- sum of deposits balance_amount
  personal_loan_count INTEGER NOT NULL, -- number of personal lending rows
  PRIMARY KEY (golden_id, currency)
);
```

**F. `prototype/spike/db.py` (new)**

- A dataclass `DbSettings` with fields `host`, `port` (int), `name`, `user` and `password`. Make it frozen.
- `settings_from_env(env=None)`:
  - if `env` is None, use `os.environ`;
  - read `SPIKE_DB_PASSWORD`. If it is missing or empty, raise `RuntimeError` with a message that names `SPIKE_DB_PASSWORD` and says to load `prototype/spike/.env`;
  - read the other four with these defaults: host `127.0.0.1`, port `5433`, name `spike`, user `spike`.
- `connect(name=None)`:
  - import `psycopg` inside this function, so the module can be imported without the driver;
  - call `settings_from_env()`;
  - return `psycopg.connect(...)` with the settings. If `name` is given, use it as the database name instead of the setting.
- `reset_schema(conn)`:
  - read `sql/schema.sql` next to this module, using a path built from `__file__`;
  - execute the whole file with one `cursor.execute` call and no parameters;
  - do not commit. The caller commits.
- Do not print or log the password anywhere.

**G. `prototype/spike/tests/test_db.py` (new)**

Two test classes, described in section 4 and section 5.

## 4. Unit test steps

1. Run: `python3 -m unittest discover -s prototype/spike/tests -p "test_db.py" -v`
2. Expected: the three tests in `SettingsTest` pass. They run without the database.
3. The integration tests in `DbIntegrationTest` need the database running (section 6). They are skipped when `SPIKE_DB_PASSWORD` is not set.

**Unit tests** (class `SettingsTest`, no database, no network):

1. `settings_from_env` with all five variables set returns a `DbSettings` with those values, and the port is an integer.
2. `settings_from_env` with only the password set uses the defaults: `127.0.0.1`, `5433`, `spike`, `spike`.
3. `settings_from_env` with no password raises `RuntimeError`, and the message names `SPIKE_DB_PASSWORD`.

## 5. Integration tests (required)

**Why required:** this is the first time the code talks to the server. A wrong host, port, password, or driver shows up here and nowhere else.

**Tests** (class `DbIntegrationTest`, skipped unless `SPIKE_DB_PASSWORD` is set):

1. `connect()` then run `SELECT 1`. The result is `1`.
2. `connect()` then run `SHOW server_version`. The value starts with `16`. This confirms the pinned major version.

## 6. Execution steps

1. Install Docker Desktop for Mac and start it. This is a one-time step.
2. From the repository root, run `cp prototype/spike/.env.example prototype/spike/.env`. Open `prototype/spike/.env` in a text editor and set `SPIKE_DB_PASSWORD` to a local password you choose.
3. Start the database: `docker compose -f prototype/spike/docker-compose.yml --env-file prototype/spike/.env up -d`
4. Check it is healthy: `docker compose -f prototype/spike/docker-compose.yml ps`. The status column shows `healthy`. Wait up to 30 seconds.
5. Create the Python environment: `python3 -m venv prototype/spike/.venv`, then `source prototype/spike/.venv/bin/activate`, then `pip install -r prototype/spike/requirements.txt`.
6. Load the settings into this terminal: `set -a; source prototype/spike/.env; set +a`
7. Run the tests: `python3 -m unittest discover -s prototype/spike/tests -p "test_db.py" -v`. Expected: all five tests pass.
8. Check the server from inside the container: `docker compose -f prototype/spike/docker-compose.yml exec db psql -U spike -d spike -c "SELECT version();"`. The output starts with `PostgreSQL 16`.

**Each new terminal:** repeat steps 5 and 6 first. The environment and the settings do not carry over.

**Stopping:** `docker compose -f prototype/spike/docker-compose.yml down` stops the database and keeps its data. Add `-v` only if you want to delete the data.

## 7. Prompt logic for each file

Paste each prompt into your coding tool, one file at a time. Check the result against section 3 before you accept it.

**Prompt for the four small files (`docker-compose.yml`, `.env.example`, `.gitignore`, `requirements.txt`)**

> Create these four files in `prototype/spike/`, exactly as specified in section 3 A to D. Do not add settings, comments or other files beyond those given.

**Prompt for `sql/schema.sql`**

> Create `prototype/spike/sql/schema.sql` with exactly the SQL in section 3 E. Do not rename any table or column.

**Prompt for `db.py`**

> Write one Python 3.11 file. Follow this spec exactly: [paste section 3 F]. Import `psycopg` only inside `connect()`, so the module imports without the driver. Read settings from environment variables only, never from a file. Never print or log the password. Add a docstring that says the module is for the local spike only and holds no secret. Use only the standard library apart from `psycopg`.

**Prompt for `tests/test_db.py`**

> Write unittest tests for `db.py`. At the top of the file, add `prototype/spike` to `sys.path`. Write the three unit tests in section 4 in a class `SettingsTest`. They must not touch the database or the network. Write the two integration tests in section 5 in a class `DbIntegrationTest`, skipped unless `SPIKE_DB_PASSWORD` is set. Pass the environment as a copy of `os.environ` where needed, and never change the real environment.

## Done when

- The three unit tests pass.
- The two integration tests pass with the database running.
- `docker compose ... ps` shows `healthy`.
- The `psql` check in section 6 step 8 prints `PostgreSQL 16`.

## Stop and ask

Stop and ask the designer, before you change the code, if:

- port 5433 is already in use on your Mac;
- the database never reaches `healthy`;
- you think the password should be stored anywhere other than `.env`.
