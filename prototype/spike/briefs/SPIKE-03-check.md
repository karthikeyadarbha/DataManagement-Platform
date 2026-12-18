# SPIKE-03: Check report and one-command run

Status: for the developer. Throwaway spike. Depends on SPIKE-00 (the database), SPIKE-01 (the source files) and SPIKE-02 (the loaded tables). Version 2: this replaces the SQLite version.

## 1. Task

Write a checker that reads the manifest, the CSV files and the PostgreSQL tables. It runs seven checks, prints a report with a PASS or FAIL line for each, and exits with code 0 if all pass, or 1 if any fail. Also write a runner that runs SPIKE-01, SPIKE-02 and SPIKE-03 in order. The checker uses `psycopg` through `db.py`. Nothing else is needed.

## 2. Goal and developer notes

**Goal.** Score the load against the planted truth, the way the test plan does. Results are measured exactly, not estimated.

**Notes**

- **Pure checks.** Write each check as a function that takes plain lists and dicts and returns a result. Only `main()` reads files or the database. This lets the unit tests run without any files or database.
- **Read only.** The checker must not change any data. Open the database connection and set `conn.read_only = True` before any query.
- **Integers.** `main()` converts amounts from the CSV files to `int`. The check functions compare integers with `==`.
- **Thresholds.** Duplicates linked must be 90% or more, from the test plan. Blank Tax IDs must match the planted count exactly. False merges must be zero. Personal loans linked must be all of them. Reconciliation must be exact to the cent, in each currency.
- **Report only.** The checks report. They do not block anything.
- **Not checked in this spike:** late files, conflicting countries, access masking, the AI gate, and timing. These are in the test plan and come later.

**The seven checks**

1. **Blank Tax IDs found.** Count the `client_crosswalk` rows with `source` = `lending`, a NULL `golden_id` and reason `blank_tax_id`. This must equal the number of `blank_tax_ids` in the manifest. Personal loans never have a blank Tax ID, so they are not counted.
2. **Duplicates linked.** For each planted duplicate name (a deposits record), find the golden ID of its true client. Use the manifest's Tax ID for that client to find its golden ID in `golden_client`. Check that the crosswalk gives the same golden ID for that record. Recall is linked divided by planted. PASS if recall is 0.90 or more.
3. **False merges.** Using the manifest's `records`, find any golden ID whose records belong to more than one `true_client_id`. Count them. Also check that the two clients of the false-merge trap have different golden IDs. PASS if the count is 0 and the trap clients are apart.
4. **Personal loans linked.** Every planted personal loan must have a non-NULL golden ID in the crosswalk. PASS if all are linked.
5. **Reconciliation, per currency.** For each currency, take the sum of `exposure_total` in `client_360`, plus the sum of `exposure_amount` for lending rows whose crosswalk golden ID is NULL. The total must equal the sum of `exposure_amount` for all lending rows in `lending.csv`. PASS if every currency matches. Also report the unmatched amount for each currency. That is the blank Tax ID gap.
6. **Load counts.** `golden_client` must have as many rows as there are distinct non-blank Tax IDs in `reference.csv`. `client_crosswalk` must have as many rows as the four CSV files together. PASS if both match.
7. **Client totals.** Work out each golden client's exposure, deposits and personal loan count per currency from the CSV files, taking the owner of each record from the manifest and leaving out rows with a blank Tax ID. Every `client_360` row must match, with none missing or extra. The reconciliation in check 5 only adds up exposure per currency, so it cannot see lost deposits or an amount on the wrong client.

**Report format** (the developer may adjust spacing, but keep the content)

```
Check                          Result   Detail
Blank Tax IDs found            PASS     6 of 6 planted
Duplicates linked (recall)     PASS     40 of 40 (100%)
False merges                   PASS     0; trap clients kept apart
Personal loans linked          PASS     20 of 20
Reconciliation per currency    PASS     all currencies match; unmatched amount shown per currency
Load counts                    PASS     golden 200; crosswalk 820
Client totals                  PASS     335 of 335 rows match
Overall                        PASS     exit 0
```

**Runner (`run_spike.py`)**

- `--out FOLDER`, default `/tmp/spike-run`. This is the only argument.
- Runs, in order, with `subprocess` and `sys.executable`:
  1. `generate_sources.py --out FOLDER`
  2. `load_exact.py --in FOLDER`
  3. `check_load.py --data FOLDER`
- The database settings come from the environment (SPIKE-00). The runner passes its environment on to each step.
- Stops at the first step that fails, and returns its exit code.
- Finds the scripts in the same folder as itself, not in the current folder.

## 3. Files to change and what to do in each

**A. `prototype/spike/check_load.py` (new)**

- Parse arguments with `argparse`: `--data` (required folder).
- Pure check functions, each returning a dict with `name`, `passed` (bool) and `detail` (text):
  - `check_blank_tax(manifest, crosswalk_rows)`
  - `check_duplicates(manifest, crosswalk_rows, golden_rows)`
  - `check_false_merges(manifest, crosswalk_rows)`
  - `check_personal(manifest, crosswalk_rows)`
  - `check_reconciliation(lending_rows, crosswalk_rows, client_rows)`
  - `check_load_counts(reference_rows, crosswalk_rows, golden_rows, all_csv_row_count)`
  - `check_client_totals(manifest, lending_rows, deposit_rows, golden_rows, client_rows)`
- `format_report(results)`: return the report as text, in the format above.
- `read_database()`: open `connect()` from `db.py`, set `read_only = True`, and return three lists of dicts, using these queries:
  - `SELECT golden_id, tax_id FROM golden_client`
  - `SELECT source, record_id, golden_id, match_reason FROM client_crosswalk`
  - `SELECT golden_id, currency, exposure_total, deposit_total, personal_loan_count FROM client_360`
  Convert each row to a dict using the cursor's column names.
- `main(argv=None)`: read the manifest with `json`, read the four CSV files with `csv.DictReader` (convert amounts with `int()`), call `read_database()`, run the seven checks, print the report, and return 0 if all pass, otherwise 1.
- Guard with `if __name__ == "__main__":` and call `sys.exit(main())`.
- Import with `from db import connect`.

**B. `prototype/spike/run_spike.py` (new)**

- Parse arguments with `argparse`: `--out` (default `/tmp/spike-run`).
- Build the three commands from the paths in section 2. Use `subprocess.run` with `sys.executable`, and pass each command as a list.
- Stop at the first failure and return its exit code. Otherwise return the exit code of the checker.
- Guard with `if __name__ == "__main__":` and call `sys.exit(main())`.

**C. `prototype/spike/tests/test_check_load.py` (new)**

Unit tests only. Use the pure check functions with small hand-made lists and dicts. No files, no database.

## 4. Unit test steps

1. Run: `python3 -m unittest discover -s prototype/spike/tests -p "test_check_load.py" -v`
2. Expected: all unit tests pass. The unit tests are:
   1. `check_blank_tax` passes when the counts match, and fails when one blank is missing.
   2. `check_duplicates` passes at 9 of 10 linked (90%), and fails at 8 of 10.
   3. `check_false_merges` fails when one golden ID holds two true clients. It also fails when the trap clients share a golden ID, and passes when both are clean.
   4. `check_personal` passes when every personal loan is linked, and fails when one is not.
   5. `check_reconciliation` passes when attributed plus unmatched equals the source total. It fails when a currency is one cent out. The detail shows the unmatched amount per currency.
   6. `check_load_counts` passes when both counts match, and fails when either does not.
   7. `main` returns 1 when any check fails and 0 when all pass. Test this through `format_report` and the result list, not through files or the database.
   8. `check_client_totals` passes when every row matches. It fails when a deposit total or a personal loan count is wrong, or when exposure sits on the wrong client.

**Integration tests:** none required. The integration class in SPIKE-02 already covers the load into PostgreSQL. The end-to-end run in section 5 is an execution step, not a test. Reading the database is also exercised there.

## 5. Execution steps

1. Start the database and set up its environment (SPIKE-00, section 6, steps 3 to 6).
2. From the repository root, run the whole spike:
   `python3 prototype/spike/run_spike.py --out /tmp/spike-run`
3. Expected: the generator and loader print their counts, then the report appears with seven lines and an overall result.
4. Check the exit code: `echo $?` should print `0`.
5. Expected results at the defaults:
   - blank Tax IDs: 6 of 6 planted;
   - duplicates linked: 40 of 40 (100%);
   - false merges: 0;
   - personal loans linked: 20 of 20;
   - reconciliation: PASS in each currency, with the unmatched amount shown for each;
   - load counts: golden 200, crosswalk 820;
   - client totals: every row matches.
6. To run the checker alone, after SPIKE-02 has loaded the database:
   `python3 prototype/spike/check_load.py --data /tmp/spike-run`

## 6. Prompt logic for each file

Paste each prompt into your coding tool, one file at a time. Check the result against section 3 before you accept it.

**Prompt for `check_load.py`**

> Write one Python 3.11 file. Use the standard library (argparse, csv, json, pathlib, sys) and `from db import connect`. It checks the output of a synthetic load against the planted truth. Follow this spec exactly: [paste section 2 "The seven checks" and section 3 A]. Write each check as a pure function over lists and dicts, returning a dict with `name`, `passed` and `detail`. Only `main()` and `read_database()` touch files or the database. Open the connection with `connect()` and set `conn.read_only = True` before any query. Use the three SQL queries given, with no parameters. Convert amounts to `int` when reading the CSV files. Format the report as the text in section 2. `main()` returns 0 if all checks pass and 1 otherwise. Add a docstring that says the checks are for a throwaway spike, and that results are reported, not enforced. Do not add any other dependency.

**Prompt for `run_spike.py`**

> Write one Python 3.11 file using only the standard library (argparse, pathlib, subprocess, sys). It runs three scripts in order: `generate_sources.py`, `load_exact.py`, and `check_load.py`, all in the same folder as this file. Follow this spec exactly: [paste section 2 "Runner" and section 3 B]. Use `subprocess.run` with `sys.executable`, and pass the arguments as a list, never as a shell string. Do not set or change any environment variable; each step inherits the environment. Stop at the first failing step and return its exit code. Add a docstring that says what the runner does. Do not add any dependency.

**Prompt for `test_check_load.py`**

> Write unittest tests for the pure check functions in `check_load.py`. At the top of the file, add `prototype/spike` to `sys.path` so the module can be imported. Write the eight tests in section 4, with small hand-made lists and dicts. Do not create any files and do not use the database. Each test must be independent of the others.

## Done when

- All unit tests pass.
- `run_spike.py` prints the report, and its exit code is 0 at the defaults.
- Every result in section 5 step 5 matches.

## Stop and ask

Stop and ask the designer, before you change the code, if:

- the reconciliation fails at the defaults, because that means the load or the checks are wrong, not the data;
- a check needs a field the manifest or the database does not have;
- the duplicate or false-merge results disagree with the manifest in a way the rules here do not explain.
