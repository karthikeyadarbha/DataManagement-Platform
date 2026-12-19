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

`B239-03`, `05`, `09`, `12`, `13`, `14`, `18` and `21`: the eight rules marked `automatic`. Rules marked `partly` or `person` need someone's judgement and have no check. The six quality rules in the data contract are not run here.

`B239-21` (masking) never passes: there is nothing to test until masking and its roles are built.

## Tests

Each check is tested against clean data and a planted fault:

```sh
prototype/workflow/.venv/bin/python -m unittest discover -s prototype/checks/tests
```
