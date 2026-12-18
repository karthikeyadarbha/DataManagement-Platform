# SPIKE-02: Exact Tax ID load into PostgreSQL

Status: for the developer. Throwaway spike. Depends on SPIKE-00 (`SPIKE-00-environment.md`, the database) and SPIKE-01 (`SPIKE-01-generator.md`, the source files). Version 2: this replaces the SQLite version, because the decision is PostgreSQL.

## 1. Task

Write a program that reads the four synthetic files from one folder, matches records on exact Tax ID, and writes three tables to the local PostgreSQL database. Everything is written in one transaction. The program uses `db.py` from SPIKE-00 for the connection and the schema file.

## 2. Goal and developer notes

**Goal.** Build the first working path from source files to published tables in the production database engine. The checks in SPIKE-03 need something real to test.

**Notes**

- **Exact Tax ID only.** No name matching and no fuzzy matching. Those are later design decisions (D4).
- **Golden clients come from `reference.csv`**, the strongest source. Make one golden client for each distinct non-blank Tax ID.
- **Golden IDs** look like `G-000001`. Number them in ascending Tax ID order, so the same input always gives the same IDs.
- **Amounts stay in their own currency.** Do not convert. Group totals by golden ID and currency.
- **Rebuild on every run.** `db.reset_schema(conn)` drops and recreates the tables. The serving store must be rebuildable (design principle 3).
- **One transaction.** If anything fails, nothing is written. Use `with connect() as conn:`, which commits on success and rolls back on error.
- **Read only.** Do not change any input file.
- **trade.csv** is read only so that its rows can be recorded as unmatched. It has no Tax ID.
- **No timestamps and no lineage** in this spike. Lineage comes later.
- **Table definitions** live in `sql/schema.sql` only. Do not write `CREATE TABLE` in this program.

**Match reasons** (the same as the schema comment)

- `exact_tax_id`: matched to a golden client.
- `blank_tax_id`: the row has no Tax ID.
- `no_tax_id_in_source`: a trade row. It has no Tax ID column.
- `no_reference_match`: a Tax ID that no reference row has. This should not occur with the generator's data.

**Crosswalk rules**

- `reference`, `lending` (commercial and personal) and `deposits`: a non-blank Tax ID found in the golden clients gives `exact_tax_id`. A blank one gives `blank_tax_id`. A non-blank one that is not found gives `no_reference_match`. `golden_id` is set only for `exact_tax_id`.
- `trade`: `golden_id` is NULL and the reason is `no_tax_id_in_source`.

**client_360 rules**

- For each lending row with a golden ID: add `exposure_amount` to `exposure_total` for that golden ID and currency. If `product_type` is `personal`, add 1 to `personal_loan_count`.
- For each deposits row with a golden ID: add `balance_amount` to `deposit_total` for that golden ID and currency.
- Make one row for each golden ID and currency pair that appears in either source. Missing totals are 0.
- Unmatched lending rows are not in `client_360`. SPIKE-03 checks them.

**Inputs and outputs**

- `--in FOLDER`: the folder that SPIKE-01 wrote. This is the only argument.
- The database comes from the environment settings in SPIKE-00. There is no `--db` argument.
- Print the row count of each of the three tables after the commit.

## 3. Files to change and what to do in each

**A. `prototype/spike/load_exact.py` (new)**

- Parse arguments with `argparse`: `--in` (required).
- `read_rows(path)`: return the CSV rows as a list of dicts. Keep the values as strings.
- `build_golden(reference_rows)`: return the golden rows and a dict from Tax ID to golden ID. Skip blank Tax IDs. Convert nothing else.
- `build_crosswalk(reference_rows, lending_rows, deposit_rows, trade_rows, tax_to_golden)`: return one dict per source row, with the keys `source`, `record_id`, `golden_id` and `match_reason`.
- `build_client_360(lending_rows, deposit_rows, crosswalk)`: convert amounts with `int()`. Return one dict per golden ID and currency, with the keys `golden_id`, `currency`, `exposure_total`, `deposit_total` and `personal_loan_count`. Use the crosswalk to find each row's golden ID.
- `write_db(conn, golden_rows, crosswalk_rows, client_rows)`: call `db.reset_schema(conn)`, then insert the rows with `cursor.executemany`. Use PostgreSQL placeholders `%s` and tuples of values. Never build SQL by string formatting.
- `main(argv=None)`: read the four files, build the rows, then inside `with connect() as conn:` call `write_db`. Afterwards, count the rows in each table and print the counts.
- Guard with `if __name__ == "__main__":` and call `sys.exit(main())`.
- Import with `from db import connect, reset_schema`. The module sits next to this file, so the import works when the script runs.

**B. `prototype/spike/tests/test_load_exact.py` (new)**

- Seven unit tests with small hand-made rows, no database. They are section 4, items 1 to 7.
- One integration class, `LoadIntegrationTest`, described in section 5.

## 4. Unit test steps

1. Run: `python3 -m unittest discover -s prototype/spike/tests -p "test_load_exact.py" -v`. Run the unit tests first, with the database not needed for them.
2. Expected: the seven unit tests pass.

**The unit tests** (class `LoadUnitTest`, no database):

1. `build_golden` gives one golden client per distinct non-blank Tax ID, numbered in ascending Tax ID order.
2. `build_golden` gives no golden ID to a row with a blank Tax ID.
3. A commercial lending row with a blank Tax ID gets `blank_tax_id` and a NULL golden ID.
4. A trade row gets `no_tax_id_in_source` and a NULL golden ID.
5. A deposits row with a known Tax ID gets its golden ID and `exact_tax_id`.
6. `build_client_360` sums exposure by golden ID and currency, includes personal rows, and counts them in `personal_loan_count`.
7. Two reference rows with the same legal name and different Tax IDs get two different golden IDs.

## 5. Integration tests (required)

**Why required:** this is the first time two components meet, the generator and the loader, and the first time the loader writes to PostgreSQL. Their formats and the database must agree.

**Class `LoadIntegrationTest`.** It uses the database `spike_test`, not `spike`, so the working data is never overwritten. Skip the class unless `SPIKE_DB_PASSWORD` is set.

1. In `setUpClass`, create the database `spike_test` if it does not exist. Connect to the `postgres` database with `connect(name="postgres")`, set `autocommit = True`, and check `pg_database`. Then create it if it is missing.
2. For each test, create a temporary folder. Run `generate_sources.py --out <temp folder>` with `subprocess` and `sys.executable`.
3. Run `load_exact.py --in <temp folder>` with `subprocess`. Copy `os.environ`, set `SPIKE_DB_NAME` to `spike_test`, and pass that copy as `env`.
4. Run step 3 a second time. The results must be the same, with no error.
5. Connect to `spike_test` and check:
   - `golden_client` has as many rows as there are distinct non-blank Tax IDs in `reference.csv`;
   - `client_crosswalk` has as many rows as the four CSV files together (at the defaults, 820);
   - the two clients of the false-merge trap (the two `reference.csv` rows with the same legal name) have different golden IDs;
   - every `client_360` row has a golden ID that exists in `golden_client`.

## 6. Execution steps

1. Start the database and set up its environment (SPIKE-00, section 6, steps 3 to 6).
2. Create the spike data: `python3 prototype/spike/generate_sources.py --out /tmp/spike-data`
3. Load it: `python3 prototype/spike/load_exact.py --in /tmp/spike-data`
4. Expected printed counts at the defaults:
   - `golden_client`: 200
   - `client_crosswalk`: 820 (200 reference, 220 lending, 200 deposits, 200 trade)
   - `client_360`: one row per golden ID and currency. The number depends on the currencies, so there is no fixed value to check.
5. Run step 3 again. The counts must be the same, and there must be no error.
6. Look at the data: `docker compose -f prototype/spike/docker-compose.yml exec db psql -U spike -d spike -c "SELECT count(*) FROM golden_client;"`

## 7. Prompt logic for each file

Paste each prompt into your coding tool, one file at a time. Check the result against section 3 before you accept it.

**Prompt for `load_exact.py`**

> Write one Python 3.11 file. Use the standard library (argparse, csv, pathlib, sys) and `from db import connect, reset_schema`. It loads four synthetic CSV files into PostgreSQL by exact Tax ID matching. Follow this spec exactly: [paste section 2 and section 3 A]. Read the files with `csv.DictReader`. Convert amounts with `int()`. Do not write any `CREATE TABLE` statement, because the tables come from `reset_schema`. Write all rows inside one `with connect() as conn:` block, and use `cursor.executemany` with `%s` placeholders. Keep each function as listed. Add a docstring that says the matching is exact Tax ID only, the amounts stay in their currency, and the database is a throwaway spike. Do not add any other dependency.

**Prompt for `test_load_exact.py`**

> Write unittest tests for `load_exact.py`. At the top of the file, add `prototype/spike` to `sys.path`. Write the seven unit tests in section 4 in a class `LoadUnitTest`, using small hand-made rows and no database. Write the integration class `LoadIntegrationTest` in section 5, skipped unless `SPIKE_DB_PASSWORD` is set. It must run the generator and the loader with `subprocess` and `sys.executable`, using `tempfile` folders and a copy of `os.environ` with `SPIKE_DB_NAME` set to `spike_test`. Each test must be independent of the others.

## Done when

- All seven unit tests pass.
- The integration class passes with the database running.
- The execution steps print the expected counts, and a second run gives the same result.

## Stop and ask

Stop and ask the designer, before you change the code, if:

- a column in the generator's CSV files has a different name from the one this brief uses;
- an integer amount does not parse;
- the integration test needs a rule that this brief does not give;
- the schema in `sql/schema.sql` needs a change to load the data.
