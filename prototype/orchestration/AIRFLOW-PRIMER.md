# Airflow primer: learn it through this project

Written for: someone new to Airflow who wants to explain this project, and Airflow in general, in an interview.

Read it with Airflow open at http://127.0.0.1:8088 (`./astro.sh start`, sign in `admin` / `admin`). Every idea below is something you can click on in the pages.

## 1. The 30-second version

> "Our governance rules are drafted from policy documents. When a document changes, the rules built on it may be wrong. I built an Airflow DAG that checks the documents once a day, tells the stewards which rules to re-check, waits until a person confirms, and then rebuilds the ontology, runs the tests and loads the changed rules into the review portal as drafts. Airflow only orders and schedules the steps. The logic is in plain scripts, and people still approve everything."

Say "prototype on my laptop" when you describe scope. Section 8 lists what is and isn't in it.

## 2. What Airflow is

Airflow is a **scheduler and orchestrator for workflows written as Python code**. It decides when each step runs, in what order, what happens on failure, and shows you the history. It does not move or transform data itself: it starts other things that do. (Here those things are two scripts.)

Why not cron? Cron starts one command at one time. Airflow adds: dependencies between steps, retries, waiting for a condition, a record of every run and its logs, a UI, and re-running one failed step. Why not Kafka or an event mesh? Those carry events between systems. Airflow runs *work* in an order. They are often used together.

## 3. The vocabulary, mapped to this project

| Term | Meaning | In this project |
| --- | --- | --- |
| **DAG** | A workflow: tasks plus the order between them, with no loops ("directed acyclic graph") | `rules_change_flow` in `dags/rules_change_flow.py` |
| **Task** | One step | `detect_changes`, `notify_stewards`, `wait_for_check`, `refresh` |
| **Operator** | A template for a kind of task (run bash, run SQL, call an API) | We use the **TaskFlow** style instead: a Python function with `@task` is the task |
| **Sensor** | A task that waits for a condition | `wait_for_check`: waits until a person has accepted the changes |
| **DAG run** | One execution of the DAG | A row in the Grid view; "manual" if triggered by hand, "scheduled" if by the clock |
| **Task instance** | One task in one run | A square in the Grid view; has a state and a log |
| **Schedule** | When runs are created | `0 7 * * *`: every day at 07:00 in `RULES_FLOW_TIMEZONE` (Asia/Kolkata here; Airflow's default is UTC) |
| **Trigger** | Starting a run by hand | `airflow dags trigger` or the Trigger button |
| **XCom** | Small values passed between tasks | Not used here. Our tasks pass nothing; each re-reads the state from the files. |
| **Connection / Variable** | Stored credentials / settings, managed in Airflow | Not used. We pass settings as environment variables (`.env`). |

Task states you will see: `queued`, `running`, `success`, `failed`, `skipped`, `up_for_reschedule` (a sensor sleeping between checks), `upstream_failed`.

## 4. The pieces that run (look at `docker ps`)

| Container | Job |
| --- | --- |
| **scheduler** | Decides which runs and tasks are due, and starts them. In this local setup it also runs the tasks (a "local" executor), which is why the scripts and the Docker socket are mounted into it. |
| **dag-processor** | Reads the files in `dags/` and keeps the parsed DAGs up to date. A syntax error shows up here as an import error. |
| **api-server** | The web page and the API (in Airflow 3 this replaced the "webserver"). |
| **triggerer** | Runs "deferrable" waits efficiently. We don't use deferrable tasks, but it is part of the standard set. |
| **postgres** | The **metadata database**: every DAG, run, task state, log pointer and setting. |

**Executors** decide where tasks run: Local (inside the scheduler, our case), Celery (a pool of worker machines), Kubernetes (one pod per task). Production setups use Celery or Kubernetes so tasks don't compete with the scheduler.

## 5. Reading our DAG, top to bottom

```python
@dag(dag_id="rules_change_flow", schedule=SCHEDULE, start_date=..., catchup=False,
     max_active_runs=1, ...)
```
- `schedule`: the cron line. `None` (our `manual` setting) means only runs when triggered.
- `start_date`: the earliest time the schedule counts from.
- `catchup=False`: **do not** create runs for every missed interval. If Airflow was off for a week, it makes one run, not seven. Catchup is a common interview topic.
- `max_active_runs=1`: only one run at a time. While one run waits for a person, a second can't start.

```python
@task.short_circuit
def detect_changes() -> bool:
```
A **short-circuit** task returns True or False. False means "skip everything downstream". That is how "nothing changed" ends the run cleanly: the later tasks show `skipped`, not `failed`.

```python
@task
def notify_stewards(): ...
```
A plain task. Anything it prints goes to the task log in the UI.

```python
@task.sensor(poke_interval=CHECK_EVERY, timeout=7*24*3600, mode="reschedule")
def wait_for_check() -> PokeReturnValue:
    changed, _ = check_source()
    return PokeReturnValue(is_done=not changed)
```
A **sensor** checks a condition every `poke_interval` seconds until it is true or `timeout` passes. Two modes:
- `poke`: the task keeps a worker slot while it sleeps. Fine for short waits.
- `reschedule`: the task **gives up the slot between checks** and goes to `up_for_reschedule`. Right for long waits like ours (up to 7 days).

The condition "is the source text unchanged versus the baseline?" becomes true when a person runs `changes.py --accept`. Airflow itself never does that. A test enforces it.

```python
@task
def refresh():
    code, out = run("refresh.py")
    if code != 0: raise RuntimeError(...)
```
Raising an exception is how a task **fails**. The run then shows failed, with the output in the log.

```python
chain(detect_changes(), notify_stewards(), wait_for_check(), refresh())
```
Sets the order. The same as `a >> b >> c >> d`.

`run(script, ...)` at the top runs one of our scripts as a subprocess and returns its exit code and output. The scripts also work by hand.

## 6. Scheduling ideas you will be asked about

- **Logical date and data interval.** Each run has a logical date, which tells a task "which period am I for?". Airflow 2 ran a daily schedule at the *end* of its interval. In Airflow 3 (what we run) a cron string uses a "cron trigger" timetable that runs at the cron time. Check the version you are asked about.
- **Catchup and backfill.** Catchup creates runs for missed intervals automatically. A backfill re-runs a date range on demand, for example after fixing a bug.
- **Idempotency.** A task should give the same result if run twice. Ours mostly does: `changes.py` only reads; `refresh.py` rewrites generated files and loads drafts that are already loaded as "already up to date". The one non-repeatable step is the baseline accept, which a person does on purpose.
- **Retries.** A task can retry a number of times after a failure, with a delay. We set none (the default is zero), because `refresh.py` failing usually means a person must look. Network-type steps, such as fetching from SharePoint, would get retries.
- **Timeouts and SLAs.** `timeout` on the sensor gives up after 7 days. A task can also have an execution timeout.
- **Trigger rules.** By default a task runs only if everything upstream succeeded. A skipped upstream skips it too, which is what the short-circuit relies on.

## 7. What to try in the UI (15 minutes)

1. Open the DAG. Look at **Graph** (the four boxes), **Code** (our file), and **Grid** (runs and task squares).
2. Click the toggle to **unpause**, then **Trigger**. Watch `detect_changes` go green and the others go pink (`skipped`). Open its **Logs**.
3. In a terminal, simulate a changed document: in `prototype/rules/source.baseline.yaml` change one hash (for example the STD-001 section 3 line), then trigger again. `notify_stewards` runs and `wait_for_check` goes to `up_for_reschedule`. Open the log: it names the rule to re-check.
4. Restore the file (`git checkout prototype/rules/source.baseline.yaml`). On the next check the sensor passes and `refresh` runs. This is the "a person accepted" step.
5. Look at **Admin → Variables / Connections**, and the **Audit Log**, to see what you did not use.
6. Break the DAG on purpose (add a syntax error to the DAG file), watch the import error appear, and fix it.

Use a short check interval for this: set `CHECK_EVERY_SECONDS=15` in `.env` and run `./astro.sh restart`. Set it back to 600 afterwards.

## 8. Be exact about scope

**What is true:** one DAG, tested end to end on Airflow 3.4 in Astro's local Docker setup; a sensor-based human gate; the scripts also run without Airflow; tests that check the DAG loads and keeps its safety rules.

**What it is not:**
- Not production. The scheduler runs as root with the Docker socket mounted, for convenience on one laptop. A real deployment runs tasks on separate workers.
- Local executor only: no Celery, no Kubernetes, no scaling.
- No alerting (email, chat), no retries, no secrets backend, no SharePoint read, no automatic re-drafting.
- It is **polling**, not event-driven: it checks once a day.

If you are asked about something not in the list of true things, say you have read about it and not built it. That is a stronger answer than guessing.

## 9. Likely questions, with short answers

**What is a DAG?** A workflow of tasks with dependencies and no cycles, defined in Python.

**Scheduler, executor, worker: what is the difference?** The scheduler decides what is due. The executor decides where it runs (inside the scheduler, on Celery workers, in Kubernetes pods). The worker is what actually runs the task.

**What is catchup?** Whether Airflow creates runs for intervals it missed. I turned it off so a restart doesn't launch a pile of runs.

**Sensor modes?** `poke` holds a slot while waiting; `reschedule` releases it between checks. I used `reschedule` because the wait can be days.

**How do tasks share data?** Small values through XCom; large data through storage such as a database or files, passing only a reference. My tasks pass nothing, because each re-reads the files.

**Why did you call scripts instead of writing the logic in the DAG?** The scripts work by hand and are testable without Airflow. The DAG stays a thin layer for order, schedule and history. Swapping the orchestrator later is a small change.

**How do you stop it running something it shouldn't?** Airflow never calls the "accept" step or approves a rule, and a test fails if the DAG file contains those commands. People approve in the portal.

**Airflow versus cron?** Cron has no dependencies, retries, history or waiting. Airflow does.

**Airflow versus Kafka or an event system?** Different jobs. Event systems move messages between systems as they happen. Airflow runs ordered work, usually on a schedule. Airflow 3 can also start runs from events, but I polled.

**How would you handle failures?** Retries with a delay for flaky steps, an alert on failure (callback, email or chat), clear task logs, and `max_active_runs` plus idempotent tasks so a re-run is safe. In my flow a failure in `refresh` stops the run and shows the output.

**How would you test a DAG?** Load it and check for import errors, assert its structure (task order, schedule, settings), and run the tasks' logic on its own. Mine does the first two in `tests/test_dag.py`, and I ran it for real in the containers.

**What changed in Airflow 3?** From what I used: the DAG API imports come from `airflow.sdk`; the web server became an API server; the DAG processor runs as its own component. Check the release notes before you quote more.

**How would you run this at scale?** Celery or Kubernetes executor, a managed service (such as MWAA, Cloud Composer or Astronomer) or self-hosted, a secrets backend for credentials, DAGs deployed from Git, and monitoring.

**What would you improve next?** Alerting on stewards' side, reading the SharePoint folder as a first task, retries on that fetch, removing the root-and-Docker-socket shortcut by running the portal step as its own service the DAG calls.

## 10. Where to read more

- Airflow's own tutorial and concepts pages (docs for the version you use).
- Astronomer's learning material for Airflow fundamentals.
- Your own files: `dags/rules_change_flow.py`, `tests/test_dag.py`, `docker-compose.override.yml`.
