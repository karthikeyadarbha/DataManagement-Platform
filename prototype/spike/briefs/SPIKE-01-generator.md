# SPIKE-01: Synthetic source generator

Status: for the developer. Throwaway spike, not the prototype. Stage 2a placeholder data only. Version 2, updated for decision D17 (personal loans of commercial clients, option B, 18 December 2026).

## 1. Task

Write a small Python program that writes four synthetic source files and a manifest of the defects it planted. It runs from one command, uses a fixed seed, and needs nothing beyond the Python 3.11 standard library.

## 2. Goal and developer notes

**Goal.** Create test data where we know every true match and every planted error in advance. Later load and matching results can then be scored exactly, not estimated.

**Notes**

- Synthetic only. Use fake names and fake Tax IDs. Never copy real client data into this folder.
- Fixed seed. Use `random.Random(seed)` and nothing else for randomness. The same seed must give the same bytes every run. Do not write timestamps into any output.
- Keep the order of random draws fixed. Changing the order changes the output, so it counts as a new dataset.
- Parameters are inputs, not constants. The defaults are spike placeholders until trial volumes are decided (Annex J item 18):
  - clients: 200
  - blank Tax ID rate: 3% of commercial lending rows
  - duplicate share: 20% of clients get a name variant in deposits
  - conflicting country rate: 2% of deposit rows
  - personal loan share: 10% of clients also hold a personal loan (decision D17, option B)
- The output folder comes from the command line. Write nothing outside it.
- CSV: UTF-8, comma-separated, header row, no index column.
- The manifest is JSON. Its `records` list every source record that belongs to the client, from all four files: reference, lending (commercial and personal), deposits and trade.
- Identifiers are format-only. LEI is 20 random uppercase letters or digits, with no check digit computed. Tax ID is 9 random digits. Person ID is 10 random digits.
- **Placeholder assumption (D17):** a personal loan is linked to its commercial client by the client's Tax ID. The data owners must confirm or replace this link. Do not treat the link as the bank's rule.

**Data model (spike only)**

Each true client has a `true_client_id` such as `C-00001`, a canonical legal name, a two-letter ISO country from a list of five, and a Tax ID. Tax IDs are unique across clients except in the false-merge trap below.

| File | Columns | Rules |
| --- | --- | --- |
| `reference.csv` | reference_id, legal_name, country, lei, registration_number, tax_id | One row per client. `legal_name` is the canonical name. This is the strongest source. |
| `lending.csv` | lending_id, borrower_name, tax_id, country, exposure_amount, currency, product_type, person_id | Commercial rows: one per client, `product_type` = "commercial", `person_id` blank. Name is canonical. Exactly `round(blank_tax_rate × clients)` of the commercial rows have a blank `tax_id`. Personal rows: for `round(personal_share × clients)` clients, one extra row with `product_type` = "personal", `borrower_name` = the client's canonical name, `tax_id` = the client's Tax ID (placeholder link), and a `person_id`. Personal rows never have a blank `tax_id`. |
| `deposits.csv` | account_id, account_name, tax_id, country, balance_amount, currency | One account per client. Name is a variant for the duplicate share (for example "Ltd" to "Limited", "&" to "and", a dropped comma). Conflicting country on the conflict rate. |
| `trade.csv` | trade_id, counterparty_name, country | One trade per client. Counterparty name is a variant. No `tax_id` column, because the trade system often lacks identifiers. |

Amounts are integers in minor units (cents) for a currency chosen per row. Balances are positive.

**Planted defects, all recorded in the manifest**

- Duplicate names: the clients chosen by the duplicate share.
- Blank Tax IDs: exact count, among the commercial lending rows.
- Conflicting countries: the conflict rate, applied to deposits.
- Personal loans: the clients chosen by the personal loan share, with the record ID of each personal row.
- False-merge trap: two different clients share one identical canonical legal name but have different Tax IDs and countries. Exact-ID matching must not merge them.

**Manifest shape**

```json
{
  "seed": 2026,
  "parameters": {"clients": 200, "blank_tax_rate": 0.03, "duplicate_share": 0.20, "conflict_rate": 0.02, "personal_share": 0.10},
  "personal_link_assumption": "tax_id",
  "true_clients": [
    {"true_client_id": "C-00001", "canonical_name": "...", "country": "GB", "tax_id": "123456789",
     "records": [{"source": "reference", "record_id": "R-00001"}, {"source": "lending", "record_id": "L-00001"}]}
  ],
  "planted": {
    "blank_tax_ids": [{"source": "lending", "record_id": "..."}],
    "duplicate_names": [{"true_client_id": "...", "source": "deposits", "record_id": "..."}],
    "conflicting_countries": [{"true_client_id": "...", "source": "deposits", "record_id": "..."}],
    "personal_loans": [{"true_client_id": "...", "source": "lending", "record_id": "..."}],
    "false_merge_trap": {"true_client_ids": ["C-00010", "C-00011"], "shared_name": "..."}
  }
}
```

## 3. Files to change and what to do in each

**A. `prototype/spike/generate_sources.py` (new)**

- Parse arguments with `argparse`: `--out` (required path), `--seed` (default 2026), `--clients` (default 200), `--blank-tax-rate` (default 0.03), `--duplicate-share` (default 0.20), `--conflict-rate` (default 0.02), `--personal-share` (default 0.10).
- Make the true clients with the seeded generator.
- Choose the false-merge trap pair. Give the second client the first one's canonical name, and record it. Do this before any source rows are built.
- Build `reference` rows (one per client).
- Build the commercial `lending` rows. Blank exactly the chosen number of Tax IDs among them and record each blank in the manifest.
- Build the personal `lending` rows for the chosen clients. Use the client's Tax ID as the placeholder link, give each row a 10-digit `person_id`, and record each row in the manifest.
- Build `deposits` rows. Apply name variants and conflicting countries, and record each in the manifest.
- Build `trade` rows. Apply counterparty name variants.
- Write the four CSV files and `manifest.json` to `--out`. Create the folder if it is missing.
- Print one line per file with its row count.
- Keep each step in its own function, so the tests can call them: `make_clients`, `plant_trap`, `make_reference`, `make_lending`, `make_personal_loans`, `make_deposits`, `make_trade`, `write_csv`, `write_manifest`, `main`.
- Guard the entry point with `if __name__ == "__main__":`.

**B. `prototype/spike/tests/test_generate_sources.py` (new)**

Use `unittest` from the standard library. Tests:

1. Same seed, two runs into two temporary folders: every file is byte-identical.
2. Different seed: `lending.csv` differs.
3. `reference.csv`, `deposits.csv` and `trade.csv` each have `clients` data rows (not counting the header). `lending.csv` has `clients` commercial rows plus `round(personal_share × clients)` personal rows.
4. Among the commercial rows of `lending.csv`, exactly `round(blank_tax_rate × clients)` have a blank `tax_id`.
5. `deposits.csv` has exactly `round(duplicate_share × clients)` names that differ from the canonical name.
6. The false-merge trap: the two clients in the manifest have the same canonical name, different Tax IDs, and different countries.
7. Every record listed in the manifest exists in its CSV file.
8. The header of `trade.csv` has no `tax_id` column.
9. The output folder is created if it does not exist.
10. Personal loans: each personal row's `tax_id` equals its client's Tax ID, no personal row has a blank `tax_id`, and there are exactly `round(personal_share × clients)` of them.

**C. `prototype/spike/README.md` (new)**

Explain in plain words: what the generator is, that the data is synthetic and the defaults are placeholders, that personal loans are linked by Tax ID as a placeholder assumption, the one command to run it, the list of output files, and how to change the parameters.

## 4. Unit test steps

1. From the repository root, run: `python3 -m unittest discover -s prototype/spike/tests -v`
2. Expected: all ten tests pass.
3. Run the generator once: `python3 prototype/spike/generate_sources.py --out /tmp/spike-data`
4. Expected: four CSV files and `manifest.json` exist. `reference`, `deposits` and `trade` have 200 data rows each. `lending` has 220 rows at the defaults (200 commercial and 20 personal). The run takes a few seconds at most.

## 5. Integration tests

None for this brief. Integration starts with SPIKE-02 (the exact-Tax-ID load), which reads these files.

## 6. Prompt logic for each file

Paste each prompt into your coding tool, one file at a time. Check the result against section 3 before you accept it.

**Prompt for `generate_sources.py`**

> Write one Python 3.11 file using only the standard library (argparse, csv, json, pathlib, random). It is a synthetic data generator for a spike. Follow this spec exactly: [paste section 2 "Data model" and section 3 A]. Use `random.Random(seed)` for all randomness, and keep the order of draws fixed. Do not use the current time. Write UTF-8 CSV with a header row and no index. Keep each step in its own function named as listed. Add a docstring that says the data is synthetic and the defaults are placeholders, and that the personal loan link is a placeholder assumption. Do not add any dependency.

**Prompt for `test_generate_sources.py`**

> Write unittest tests for `generate_sources.py` using only the standard library. Import the module by path from `prototype/spike/`. Use `tempfile` for output folders. Write the ten tests listed in section 3 B, with the exact assertions described there. Each test must be independent and must not depend on another test's output.

**Prompt for `README.md`**

> Write a short README in plain English for a non-specialist reader. Cover: what the generator is, that its data is synthetic, that the defaults are placeholders until trial volumes are decided, that personal loans are linked to clients by Tax ID as a placeholder assumption, the one command to run it, the list of output files with one line each, and how to change the parameters. Keep it under one page.

## Done when

- All ten tests pass.
- The one-line command writes four CSV files and `manifest.json`. `reference`, `deposits` and `trade` have 200 data rows each, and `lending` has 220.
- Running the command twice gives identical bytes.

## Stop and ask

Stop and ask the designer, before you change the code, if:

- a rule here cannot be built as written;
- you need a field that is not in the data model;
- the trap pair cannot be made to satisfy the test;
- the data owners give a different link for personal loans than Tax ID.
