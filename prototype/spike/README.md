# Spike: generate, load and check

This throwaway spike makes up bank data with errors planted on purpose, loads it into a local PostgreSQL database by matching on exact Tax ID, and checks the result against what was planted.

**All data is synthetic.** Names and identifiers are invented. Never put real client data in this folder.

## Set up (once)

Follow [SPIKE-00](briefs/SPIKE-00-environment.md), section 6. You need Docker Desktop. The database listens on port **5433**.

## Run everything

From the repository root:

```sh
docker compose -f prototype/spike/docker-compose.yml --env-file prototype/spike/.env up -d
source prototype/spike/.venv/bin/activate
set -a; source prototype/spike/.env; set +a
python3 prototype/spike/run_spike.py
```

This generates the data in `/tmp/spike-run`, loads it and prints a PASS or FAIL report.

**Warning:** every load drops the four tables and rebuilds them, so any changes you made by hand are lost.

## Run one step

| Step | Command (each starts with `python3 prototype/spike/`) |
| --- | --- |
| Generate | `generate_sources.py --out /tmp/spike-data` |
| Load | `load_exact.py --in /tmp/spike-data` |
| Check | `check_load.py --data /tmp/spike-data` |

The load writes four tables, and each holds every column the data contract (`contract/customer.odcs.yaml`) lists:

| Table | Contents |
| --- | --- |
| `golden_client` | One row per client, with status, LEI, registration number, and the load ID and time |
| `client_crosswalk` | Which client each source record belongs to, or why it has none, with the dates it holds from and to |
| `match_decision` | How each match was made (the spike writes only automatic matches by the rule engine) |
| `client_360` | Totals per client and currency, with the date each figure is as of |

Loans with no Tax ID are left out of `client_360`, so some client totals are incomplete. The report shows the missing amount.

Every load carries a load ID and a load time. The figures are as of the day before the load (T+1). To repeat a load exactly, pass both: `load_exact.py --in /tmp/spike-data --load-id L-TEST --load-time 2026-12-22T06:00:00+00:00`.

The generator gives every fifth client no LEI, and the rest a valid, unique 20-character LEI (ISO 17442 check digits).

To run the tests: `python3 -m unittest discover -s prototype/spike/tests`

## What the generator writes

The generator needs only the Python standard library (3.9 or later).

| File | Contents |
| --- | --- |
| `reference.csv` | One row per client with the correct legal name, country and Tax ID |
| `lending.csv` | One commercial loan per client, plus personal loans for some clients |
| `deposits.csv` | One account per client, with some names written differently and some countries wrong |
| `trade.csv` | One trade per client, with the name written differently and no Tax ID |
| `manifest.json` | The answer key: each client's records and every planted error |

Amounts are whole numbers in cents (or pence).

The data also holds one trap: two different clients with the same legal name, but different Tax IDs and countries. Matching must keep them apart.

## Change the generator's parameters

| Option | Default | Meaning |
| --- | --- | --- |
| `--seed` | 2026 | The same seed and settings give the same files, byte for byte |
| `--clients` | 200 | Number of clients (at least 2) |
| `--blank-tax-rate` | 0.03 | Share of commercial loans with no Tax ID |
| `--duplicate-share` | 0.20 | Share of clients whose name differs in deposits |
| `--conflict-rate` | 0.02 | Share of deposit rows with a wrong country |
| `--personal-share` | 0.10 | Share of clients who also hold a personal loan |

The defaults are placeholders until trial volumes are decided.

**Placeholder assumption:** a personal loan is linked to its commercial client by the client's Tax ID. The data owners have not confirmed this. It is not the bank's rule.

## A steward's examples

To test the checks against a person's judgement, give a steward [examples/STEWARD.md](examples/STEWARD.md) and the blank sheet `examples/records.csv`. Then run:

```sh
python3 run_examples.py
```

It reports, per example, where the load disagrees with the steward and whether a check noticed. It covers three checks (blank Tax IDs, false merges, client totals), needs no database, and does not test the step that writes to PostgreSQL.
