"""Rules change flow: from a changed source document to drafts waiting in the portal.

Runs once a day (07:00), or only when triggered by hand. It only calls the scripts that already do the work, so each step also
works by hand without Airflow:

  1. detect_changes   rules/changes.py. No change: the run ends here (later tasks skip).
  2. notify_stewards  Lists the changed sections and the rules that cite them. It logs
                      and writes a report file; wiring a mail or chat message is left to
                      the bank.
  3. wait_for_check   Waits, for up to 7 days, until a person has re-drafted the rules and
                      recorded that they match the new text (the accept option of
                      changes.py). Airflow never records that itself.
  4. refresh          refresh.py: owners, quote checks, ontology build, tests, then the
                      portal backup and load of new or reworded rules as DRAFTS.

Nothing here approves a rule. Approval stays in the portal, with people.
While a run waits at step 3, no second run starts (max_active_runs=1).

Settings (environment): PROTOTYPE_DIR, PROTOTYPE_PYTHON, CHECK_EVERY_SECONDS (default 600),
RULES_FLOW_SCHEDULE (a cron line; default "0 7 * * *"; "manual" means only when triggered),
RULES_FLOW_TIMEZONE (the time zone the cron line is read in; default UTC, for example Asia/Kolkata).
"""

import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from airflow.sdk import chain, dag, task
from airflow.sdk.bases.sensor import PokeReturnValue

PROTOTYPE = Path(os.environ.get("PROTOTYPE_DIR", Path(__file__).resolve().parents[2]))
_VENV = PROTOTYPE / "workflow" / ".venv" / "bin" / "python"
PYTHON = os.environ.get("PROTOTYPE_PYTHON") or (str(_VENV) if _VENV.exists() else sys.executable)
_SCHEDULE = os.environ.get("RULES_FLOW_SCHEDULE", "0 7 * * *")
SCHEDULE = None if _SCHEDULE.strip().lower() in ("manual", "none", "") else _SCHEDULE
TIMEZONE = ZoneInfo(os.environ.get("RULES_FLOW_TIMEZONE", "UTC"))  # a wrong name stops the DAG loading
CHECK_EVERY = int(os.environ.get("CHECK_EVERY_SECONDS", "600"))
REPORTS = Path(__file__).resolve().parents[1] / "reports"
CHANGED, NO_BASELINE, UNREADABLE = 1, 3, 2


def run(script, *args):
    """(exit code, output) of one of the prototype's scripts."""
    done = subprocess.run([PYTHON, script, *args], cwd=PROTOTYPE,
                          capture_output=True, text=True)
    return done.returncode, (done.stdout + done.stderr).strip()


def check_source():
    """(changed?, text). Raises if the documents cannot be read or there is no baseline."""
    code, out = run("rules/changes.py")
    if code in (0, CHANGED):
        return code == CHANGED, out
    raise RuntimeError(f"changes.py could not compare the documents (exit {code}): {out}")


@dag(dag_id="rules_change_flow", schedule=SCHEDULE, start_date=datetime(2026, 12, 1, tzinfo=TIMEZONE),
     catchup=False, max_active_runs=1, doc_md=__doc__,
     tags=["governance", "rules"])
def rules_change_flow():
    @task.short_circuit
    def detect_changes() -> bool:
        changed, out = check_source()
        print(out)
        return changed

    @task
    def notify_stewards():
        _, out = check_source()
        REPORTS.mkdir(exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        (REPORTS / f"changes-{stamp}.txt").write_text(out + "\n", encoding="utf-8")
        print("A source document changed. Stewards: re-check these rules.\n" + out)

    @task.sensor(poke_interval=CHECK_EVERY, timeout=7 * 24 * 3600, mode="reschedule")
    def wait_for_check() -> PokeReturnValue:
        changed, _ = check_source()
        return PokeReturnValue(is_done=not changed)

    @task
    def refresh():
        code, out = run("refresh.py")
        print(out)
        if code != 0:
            raise RuntimeError(f"refresh.py stopped (exit {code}); see the log above")

    chain(detect_changes(), notify_stewards(), wait_for_check(), refresh())


rules_change_flow()
