# Quality checks for approved rules

Runs the BCBS 239 rules that a program can pass or fail, against the synthetic spike database. Pass and fail come from this code, never from a model.

**Trial only.** The checks were written by a model and no person has reviewed them.

## Run

You need the [spike database](../spike/README.md) loaded and the [approval portal](../workflow/README.md) running. From the repository root:

```sh
python3 prototype/spike/generate_sources.py --out /tmp/spike-run   # only if the folder is gone
set -a; source prototype/spike/.env; source prototype/workflow/.env; set +a
prototype/workflow/.venv/bin/python prototype/checks/run_checks.py
```

The generator's default settings give the same files every time. If you loaded the spike with other settings, pass that folder with `--data`.

This runs only rules the portal shows as approved. Add `--trial` to run the others too; their results are marked **does not count**.

Results are stored in the portal (**Check results**), where they are added and never changed. The assistant reads them with `get_check_results`; it cannot start a run.

## What a result means

| Result | Meaning |
| --- | --- |
| pass | What the check tests holds. Read what it does not test. |
| fail | It does not hold |
| not run | It could not be tested: no data, no table, or half of the rule is untestable |

A result **counts** only if the rule was approved in the exact wording the check was written for. If the approved wording differs, the check does not run until someone reviews it and updates its `written_for` fingerprint in [checks.py](checks.py).

## Checks

`B239-03`, `05`, `09`, `12`, `13`, `14`, `18` and `21`: eight BCBS 239 rules marked `automatic`. Rules marked `partly` or `person` need someone's judgement and have no check. The six quality rules in the data contract are not run here.

`ART-01` and `SOP-21` (from the CDE pack and the stewardship procedure) work on attributes, not rules about whole tables. Their scope and severity are read from the rule register's `quality:` block and resolved against the contract, so there is one list, not two:

| Check | What it does | Severity |
| --- | --- | --- |
| `ART-01` | Counts nulls, in the database, in every required attribute that carries a register CDE (today `golden_id`, `legal_name`, `exposure_total`). Any null fails. | BLOCKER |
| `SOP-21` | Records the null rate of every register-CDE attribute and compares it with the last recorded load. A rise of more than 2 percentage points fails and opens one P1 incident for that attribute. The first load only records a baseline. | P1 |

Only the two totals come back from the database, never a value. Results, null counts and incidents are written in one transaction. The database allows one open incident for a rule and attribute, so a second run does not open another. A trial run (`--trial`) records results marked "does not count" and opens no incident. A column that is missing from the database (for example `lei` in the older spike load) is "not run", never a pass. Close an incident, with who and why, with `docker compose run --rm init python manage.py close-incident NUMBER --by NAME --note "why"` in the portal folder.

`B239-21` (masking) never passes: there is nothing to test until masking and its roles are built.

## Tests

Each check is tested against clean data and a planted fault:

```sh
prototype/workflow/.venv/bin/python -m unittest discover -s prototype/checks/tests
```
