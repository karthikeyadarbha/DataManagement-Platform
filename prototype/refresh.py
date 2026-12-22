"""Bring everything that depends on the rule files up to date, in one command.

  workflow/.venv/bin/python refresh.py [--no-portal] [--full] [--ignore-changes]

In order, stopping at the first problem:
  1. changes   a source document changed since the rules were last checked: stop and
               list the rules to re-check (changes.py --accept records they have been)
  2. owners    a rule has no owner entry: add one (the Data Management Lead, proposed)
  3. rules     every quote is still in the section it cites; rendered rule files rewritten
  4. ontology  the graphs, diagrams, quality matrix and trace pages rebuilt
  5. tests     rules, model and ontology tests (--full adds the portal and assistant)
  6. portal    back up the database, then load new or reworded rules as DRAFTS

It never approves anything and never records a change as accepted. People approve in
the portal. The assistant and the portal's Quality page read the files themselves, so
neither needs a restart for a rule change.
"""

import datetime
import os
import re
import subprocess
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("Run this with workflow/.venv/bin/python (it needs PyYAML).")

HERE = Path(__file__).resolve().parent
# REFRESH_PYTHON: one interpreter with PyYAML and rdflib, for a machine (such as the Airflow
# container) that has no per-folder environments. Otherwise each folder uses its own.
_ONE = os.environ.get("REFRESH_PYTHON")
PY = Path(_ONE) if _ONE else HERE / "workflow" / ".venv" / "bin" / "python"
ONTOLOGY_PY = Path(_ONE) if _ONE else HERE / "ontology" / ".venv" / "bin" / "python"
OWNERS = HERE / "model" / "customer.owners.yaml"
REGISTERS = [HERE / "rules" / "standards.rules.yaml", HERE / "rules" / "bcbs239.rules.yaml"]
DEFAULT_OWNER = "Data Management Lead"
BASIS = {
    "STD": "Owner of CPB-DG-STD-001.",
    "SOP": "SOP-002 names no owner. The Data Management Lead is first in its audience.",
    "ART": "ART-003 names no owner for its rules. The Data Management Lead is first in its audience.",
    "B239": "BCBS 239 names no owner for the product. The Data Management Lead is first in its audience.",
}


def rule_ids():
    found = []
    for path in REGISTERS:
        found += [r["id"] for r in yaml.safe_load(path.read_text(encoding="utf-8"))["rules"]]
    return found


def missing_owners(ids, owners_text):
    have = set(re.findall(r"^  rule:(\S+?):", owners_text, re.M))
    return [i for i in ids if i not in have]


def owner_lines(ids):
    return [f"  rule:{i}: {{owner: {DEFAULT_OWNER}, basis: "
            f"{BASIS.get(i.split('-')[0], 'Proposed owner; no document names one.')}}}"
            for i in ids]


def sync_summary(output):
    """The lines of manage.py sync that say what was loaded."""
    return [l.strip() for l in output.splitlines()
            if l.startswith(("Added", "Drafts for review"))]


def nothing_new(summary):
    drafts = next((l for l in summary if l.startswith("Drafts for review")), "")
    terms = next((l for l in summary if l.startswith("Added")), "")
    return ("0 new, 0 reworded" in drafts and "Added 0, changed 0" in terms)


def run(command, cwd, env_file=False):
    if env_file:
        command = ["bash", "-c", "set -a; . ./.env; set +a; exec \"$@\"", "_", *command]
    done = subprocess.run(command, cwd=cwd, capture_output=True, text=True)
    return done.returncode == 0, (done.stdout + done.stderr).strip()


def step(name, ok, detail=""):
    print(f"{'ok    ' if ok else 'STOPPED'} {name}" + (f": {detail}" if detail else ""))
    return ok


def show(output, lines=12):
    for line in output.splitlines()[-lines:]:
        print(f"        {line}")


def portal(full):
    ok, out = run(["docker", "info"], HERE)
    if not ok:
        return step("portal", True, "skipped, Docker is not running (start it and run again)")
    flow = HERE / "workflow"
    ok, out = run(["docker", "compose", "ps", "--status", "running", "--services"], flow)
    if "db" not in out.split():
        return step("portal", True, "skipped, the portal is not running (docker compose up -d)")
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = flow / "backups" / f"workflow-before-refresh-{stamp}.sql"
    dump = subprocess.run(["docker", "compose", "exec", "-T", "db", "pg_dump", "-U",
                           "workflow_owner", "workflow"], cwd=flow, capture_output=True)
    if dump.returncode != 0 or not dump.stdout:
        return step("portal", False, "the backup failed, so nothing was loaded")
    backup.write_bytes(dump.stdout)
    ok, out = run(["docker", "compose", "run", "--rm", "init", "python", "manage.py", "sync"], flow)
    if not ok:
        show(out)
        return step("portal", False, f"sync failed; the backup is {backup.name}")
    summary = sync_summary(out)
    if nothing_new(summary):
        backup.unlink()
        return step("portal", True, "already up to date")
    step("portal", True, f"loaded as drafts, nothing approved; backup {backup.name}")
    for line in summary:
        print(f"        {line}")
    return True


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    rules = HERE / "rules"
    ok, out = run([str(PY), "changes.py"], rules)
    if not ok and "--ignore-changes" not in args:
        show(out, 30)
        step("changes", False, "re-check the rules above, then run rules/changes.py --accept")
        return 1
    step("changes", True, "source text matches what the rules were checked against"
         if ok else "ignored (--ignore-changes)")
    owners_text = OWNERS.read_text(encoding="utf-8")
    missing = missing_owners(rule_ids(), owners_text)
    if missing:
        OWNERS.write_text(owners_text.rstrip("\n") + "\n" + "\n".join(owner_lines(missing)) + "\n",
                          encoding="utf-8")
        step("owners", True, f"added {DEFAULT_OWNER} (proposed) for {', '.join(missing)}")
    else:
        step("owners", True, "every rule has an owner entry")
    for tool in ("standards_tool.py", "rules_tool.py"):
        ok, out = run([str(PY), tool, "--write"], rules)
        if not step(f"rules ({tool})", ok, out.splitlines()[-1] if ok and out else ""):
            show(out)
            return 1
    ok, out = run([str(ONTOLOGY_PY), "build_governance.py"], HERE / "ontology")
    if not step("ontology", ok, "graphs, diagrams and pages rebuilt" if ok else ""):
        show(out)
        return 1
    suites = [("rules", PY, "rules"), ("model", PY, "model"), ("ontology", ONTOLOGY_PY, "ontology")]
    for name, py, folder in suites:
        ok, out = run([str(py), "-m", "unittest", "discover", "-s", "tests"], HERE / folder)
        if not step(f"tests ({name})", ok, out.splitlines()[-1] if ok else ""):
            show(out, 25)
            return 1
    if "--full" in args:
        ok, out = run([str(PY), "-m", "unittest", "discover", "-s", "tests"],
                      HERE / "workflow", env_file=True)
        if not step("tests (portal)", ok, out.splitlines()[-1] if ok else ""):
            show(out, 25)
            return 1
        ok, out = run(["docker", "compose", "run", "--rm", "-e", "PYTHONDONTWRITEBYTECODE=1",
                       "-v", f"{HERE / 'mcp'}:/app/mcp:ro", "mcp", "python", "-m", "unittest",
                       "discover", "-s", "tests"], HERE / "mcp")
        if not step("tests (assistant)", ok, out.splitlines()[-1] if ok else ""):
            show(out, 25)
            return 1
    if "--no-portal" in args:
        step("portal", True, "skipped (--no-portal)")
        return 0
    return 0 if portal("--full" in args) else 1


if __name__ == "__main__":
    sys.exit(main())
