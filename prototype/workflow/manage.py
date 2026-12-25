"""Set up the portal's database and manage users. Needs the owner password.

  python manage.py init          create tables, app user, load the glossary once
  python manage.py sync          bring unapproved terms up to the glossary file,
                                 and send new drafts of concepts and rules
  python manage.py demo-users    made-up users, password DEMO_PASSWORD
  python manage.py lock-demo-users   stop the made-up users signing in (for a shared server)
  python manage.py add-user NAME --role viewer|steward|approver [--owner ROLE]
  python manage.py export        print the glossary as YAML
"""

import argparse
import getpass
import os
import sys
from pathlib import Path

import yaml
from psycopg import sql
from psycopg.types.json import Jsonb

import store

HERE = Path(__file__).resolve().parent
MODEL_DIR = Path(os.environ.get("MODEL_DIR", HERE.parent / "model"))
ONTOLOGY_DIR = Path(os.environ.get("ONTOLOGY_DIR", HERE.parent / "ontology"))
RULES_DIR = Path(os.environ.get("RULES_DIR", HERE.parent / "rules"))
MIN_PASSWORD = 12

DEMO_USERS = [
    ("viewer", "viewer", None),
    ("steward", "steward", None),
    ("approver-client", "approver", "Head of commercial client data"),
    ("approver-lending", "approver", "Head of Commercial Lending"),
    ("approver-deposits", "approver", "Head of deposits"),
    ("approver-trade", "approver", "Head of Trade Finance"),
    ("approver-reference", "approver", "Reference data steward"),
    ("approver-data", "approver", "Data Management Lead"),
    ("approver-client-ops", "approver", "Head of Client Operations"),
    ("approver-onboarding", "approver", "Head of Commercial Onboarding"),
    ("approver-credit", "approver", "Head of Commercial Credit"),
    ("approver-chief-credit", "approver", "Chief Credit Officer"),
    ("approver-crime", "approver", "Head of Financial Crime / KYC"),
    ("approver-private", "approver", "Head of Private Banking"),
    ("approver-wealth", "approver", "Head of Private Wealth Advisory"),
    ("approver-sales-ops", "approver", "Division Sales Operations Lead"),
    ("approver-collateral", "approver", "Head of Collateral Management"),
    ("approver-product", "approver", "Head of Product Management"),
    ("approver-cash", "approver", "Head of Cash Management"),
    ("approver-compliance", "approver", "Head of Compliance"),
    ("approver-privacy", "approver", "Data Protection Officer (DPO)"),
]

GRANTS = """
GRANT SELECT ON users, questions TO workflow_app;
GRANT SELECT, UPDATE ON terms TO workflow_app;
GRANT SELECT, INSERT, UPDATE ON items TO workflow_app;
GRANT SELECT, INSERT, UPDATE ON proposals TO workflow_app;
GRANT SELECT, INSERT ON comments, log, check_results, source_scans,
  quality_measures, dq_incidents TO workflow_app;
GRANT USAGE ON SEQUENCE proposals_id_seq, comments_id_seq, log_id_seq,
  check_results_id_seq, source_scans_id_seq, quality_measures_id_seq,
  dq_incidents_id_seq TO workflow_app;
"""


def owner_connection(dbname=None):
    return store.connect(
        user="workflow_owner",
        password=os.environ["OWNER_DB_PASSWORD"],
        dbname=dbname,
    )


def init(conn, model_dir=MODEL_DIR):
    """Safe to run again: existing terms and decisions are never overwritten."""
    with conn.transaction():
        conn.execute((HERE / "schema.sql").read_text(encoding="utf-8"))
        exists = conn.execute(
            "SELECT 1 FROM pg_roles WHERE rolname = 'workflow_app'"
        ).fetchone()
        verb = sql.SQL("ALTER" if exists else "CREATE")
        conn.execute(
            sql.SQL("{} ROLE workflow_app LOGIN PASSWORD {}").format(
                verb, sql.Literal(os.environ["APP_DB_PASSWORD"])
            )
        )
        conn.execute(GRANTS)
        if conn.execute("SELECT count(*) AS n FROM terms").fetchone()["n"]:
            return False
        load_glossary(conn, model_dir)
    return True


def load_glossary(conn, model_dir):
    read = lambda name: yaml.safe_load(
        (model_dir / name).read_text(encoding="utf-8")
    )
    for item in read("customer.model.yaml")["open_questions"]:
        conn.execute(
            "INSERT INTO questions (id, question, owner) VALUES (%s, %s, %s)"
            " ON CONFLICT (id) DO NOTHING",
            (item["id"], item["question"], item["owner"]),
        )
    for position, term in enumerate(read("customer.glossary.yaml")["terms"]):
        insert_term(conn, position, term)


def insert_term(conn, position, term):
    conn.execute(
        "INSERT INTO terms (id, position, name, definition, owner, status,"
        " cde, fields, related, open_question, history)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (term["id"], position, term["name"], term["definition"],
         term["owner"], term["status"], term.get("cde"),
         Jsonb(term.get("fields", [])), Jsonb(term.get("related", [])),
         term.get("open_question"), Jsonb(term.get("history", []))),
    )


def sync(conn, model_dir=MODEL_DIR):
    """Bring unapproved terms up to the glossary file, without erasing anything.

    An approved term is never changed. Comments, proposals and answered
    questions stay. A changed term gets a new version, so a proposal made
    against the old text cannot be approved over the new one.
    Returns the IDs that were added, changed and left because they are approved.
    """
    glossary = yaml.safe_load(
        (model_dir / "customer.glossary.yaml").read_text(encoding="utf-8")
    )
    added, changed, approved = [], [], []
    with conn.transaction():
        rows = conn.execute("SELECT * FROM terms FOR UPDATE").fetchall()
        current = {row["id"]: row for row in rows}
        for position, term in enumerate(glossary["terms"]):
            row = current.get(term["id"])
            wanted = {
                "name": term["name"], "definition": term["definition"],
                "owner": term["owner"], "cde": term.get("cde"),
                "fields": term.get("fields", []),
                "related": term.get("related", []),
            }
            if row is None:
                insert_term(conn, position, term)
                added.append(term["id"])
                detail = "added"
            else:
                different = [k for k, v in wanted.items() if row[k] != v]
                if not different:
                    continue
                if row["status"] == "approved":
                    approved.append(term["id"])
                    continue
                conn.execute(
                    "UPDATE terms SET position = %s, name = %s, definition = %s,"
                    " owner = %s, cde = %s, fields = %s, related = %s,"
                    " version = version + 1 WHERE id = %s",
                    (position, wanted["name"], wanted["definition"],
                     wanted["owner"], wanted["cde"], Jsonb(wanted["fields"]),
                     Jsonb(wanted["related"]), term["id"]),
                )
                changed.append(term["id"])
                detail = "changed " + ", ".join(different)
            conn.execute(
                "INSERT INTO log (username, action, term_id, detail)"
                " VALUES ('sync', 'updated from glossary file', %s, %s)",
                (term["id"], detail),
            )
    return added, changed, approved


def review_drafts():
    """The concepts, relations and rules in the files, as review_items builds them."""
    sys.path.insert(0, str(MODEL_DIR))
    import review_items
    return review_items.load(ONTOLOGY_DIR / "customer.concepts.yaml",
                             RULES_DIR / "bcbs239.rules.yaml", MODEL_DIR,
                             RULES_DIR / "standards.rules.yaml")


def sync_items(conn, drafts=None, model_dir=MODEL_DIR, keep_submitted=False,
               by="model-drafter"):
    """Send drafts to the portal, logged under whatever drafted them.

    A new or reworded item arrives as a draft. Whatever was approved stays in
    force until the new wording is approved. A rejected wording is not sent again.
    keep_submitted leaves alone anything a steward has sent to its owner, for a
    drafter whose answers can change from run to run.
    Returns the IDs that were added and redrafted.
    """
    drafts = review_drafts() if drafts is None else drafts
    model = yaml.safe_load(
        (model_dir / "customer.model.yaml").read_text(encoding="utf-8"))
    added, redrafted = [], []

    def log(action, item_id):
        conn.execute(
            "INSERT INTO log (username, action, item_id)"
            " VALUES (%s, %s, %s)", (by, action, item_id))

    with conn.transaction():
        for question in model["open_questions"]:
            conn.execute(
                "INSERT INTO questions (id, question, owner) VALUES (%s, %s, %s)"
                " ON CONFLICT (id) DO NOTHING",
                (question["id"], question["question"], question["owner"]))
        current = {row["id"]: row for row in
                   conn.execute("SELECT * FROM items FOR UPDATE").fetchall()}
        for position, draft in enumerate(drafts):
            row = current.get(draft["id"])
            evidence = Jsonb([list(pair) for pair in draft["evidence"]])
            flow = Jsonb(draft["flow"]) if draft.get("flow") else None
            if row is None:
                conn.execute(
                    "INSERT INTO items (id, position, kind, title, statement,"
                    " drafted, evidence, owner, drafted_owner, owner_basis,"
                    " first_batch, state, open_question, element, flow) VALUES (%s,"
                    " %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'drafted', %s, %s, %s)",
                    (draft["id"], position, draft["kind"], draft["title"],
                     draft["statement"], draft["statement"], evidence,
                     draft["owner"], draft["owner"], draft["owner_basis"],
                     draft["first_batch"], draft["open_question"],
                     draft.get("element"), flow))
                added.append(draft["id"])
                log("drafted", draft["id"])
                continue
            if keep_submitted and row["state"] == "submitted":
                continue
            wording = draft["statement"]
            new_wording = (wording != row["drafted"]
                           and wording not in row["rejected"])
            if new_wording:
                conn.execute(
                    "UPDATE items SET title = %s, statement = %s, drafted = %s,"
                    " evidence = %s, state = %s, checked_by = NULL,"
                    " open_question = %s, element = %s, flow = %s,"
                    " version = version + 1 WHERE id = %s",
                    (draft["title"], wording, wording, evidence,
                     "approved" if wording == row["approved"] else "drafted",
                     draft["open_question"], draft.get("element"), flow,
                     draft["id"]))
                redrafted.append(draft["id"])
                log("redrafted", draft["id"])
            elif row["state"] == "drafted":
                # Keep what the steward checks against up to date.
                conn.execute("UPDATE items SET evidence = %s WHERE id = %s",
                             (evidence, draft["id"]))
            # A correction of the owners file reaches items still in draft.
            # A new mapping brings its element's owner with it.
            moved = (draft["owner"] != row["drafted_owner"]
                     or (new_wording and draft["kind"] == "mapping"))
            if moved and (new_wording or row["state"] == "drafted"):
                conn.execute(
                    "UPDATE items SET owner = %s, drafted_owner = %s,"
                    " owner_basis = %s, version = version + 1 WHERE id = %s",
                    (draft["owner"], draft["owner"], draft["owner_basis"],
                     draft["id"]))
    return added, redrafted


def add_user(conn, username, role, owner, password, iterations=store.ITERATIONS):
    username = username.strip().lower()
    if len(password) < MIN_PASSWORD:
        raise SystemExit(f"Use a password of at least {MIN_PASSWORD} characters.")
    if (role == "approver") != bool(owner):
        raise SystemExit("An approver needs --owner; other roles must not have it.")
    conn.execute(
        "INSERT INTO users (username, password_hash, role, owner_role)"
        " VALUES (%s, %s, %s, %s) ON CONFLICT (username) DO UPDATE SET"
        " password_hash = EXCLUDED.password_hash, role = EXCLUDED.role,"
        " owner_role = EXCLUDED.owner_role",
        (username, store.hash_password(password, iterations), role, owner),
    )


# Well formed, so a sign-in attempt is refused cleanly, and no password can produce it.
LOCKED_HASH = "pbkdf2$1$00$00"


def lock_demo_users(conn):
    """Stop the made-up users signing in. Their history stays, as other records name them."""
    names = [username for username, _, _ in DEMO_USERS]
    rows = conn.execute(
        "UPDATE users SET password_hash = %s WHERE username = ANY(%s) RETURNING username",
        (LOCKED_HASH, names)).fetchall()
    return sorted(r["username"] for r in rows)


def close_incident(conn, incident_id, by, note):
    """Closing an incident is a person's decision: it is logged with who and why."""
    note = (note or "").strip()
    if not note:
        raise SystemExit("A closing note is required.")
    with conn.transaction():
        row = conn.execute(
            "UPDATE dq_incidents SET state = 'closed', closed_at = now(), closed_by = %s,"
            " closing_note = %s WHERE id = %s AND state = 'open'"
            " RETURNING rule_id, attribute", (by, note, incident_id)).fetchone()
        if row is None:
            raise SystemExit(f"No open incident {incident_id}.")
        conn.execute("INSERT INTO log (username, action, item_id, detail) VALUES"
                     " (%s, 'closed incident', %s, %s)",
                     (by, row["rule_id"], f"{row['attribute']}: {note}"))
    return f"Closed incident {incident_id} ({row['rule_id']}, {row['attribute']})."


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init")
    commands.add_parser("demo-users")
    commands.add_parser("lock-demo-users")
    commands.add_parser("sync")
    commands.add_parser("export")
    close = commands.add_parser("close-incident")
    close.add_argument("incident_id", type=int)
    close.add_argument("--by", required=True, help="who is closing it")
    close.add_argument("--note", required=True, help="why it is closed")
    new = commands.add_parser("add-user")
    new.add_argument("username")
    new.add_argument("--role", required=True,
                     choices=["viewer", "steward", "approver"])
    new.add_argument("--owner", help="owner role, for approvers")
    args = parser.parse_args(argv)

    with owner_connection() as conn:
        if args.command == "init":
            print("Glossary loaded." if init(conn) else "Database already set up.")
        elif args.command == "sync":
            added, changed, approved = sync(conn)
            print(f"Added {len(added)}, changed {len(changed)} term(s).")
            if approved:
                print("Approved, so left as they are: " + ", ".join(approved))
            added, redrafted = sync_items(conn)
            print(f"Drafts for review: {len(added)} new, {len(redrafted)} reworded.")
        elif args.command == "close-incident":
            print(close_incident(conn, args.incident_id, args.by, args.note))
        elif args.command == "demo-users":
            password = os.environ.get("DEMO_PASSWORD", "")
            for username, role, owner in DEMO_USERS:
                add_user(conn, username, role, owner, password)
                print(f"{username:20} {role:9} {owner or ''}")
        elif args.command == "lock-demo-users":
            locked = lock_demo_users(conn)
            print(f"Locked {len(locked)} made-up user(s): they cannot sign in.")
        elif args.command == "add-user":
            add_user(conn, args.username, args.role, args.owner,
                     getpass.getpass("Password: "))
            print(f"Saved user {args.username}.")
        else:
            sys.stdout.write(
                "# Exported from the portal, which is the record. Do not edit.\n"
            )
            yaml.safe_dump(store.export_glossary(conn), sys.stdout,
                           sort_keys=False, allow_unicode=True, width=100)


if __name__ == "__main__":
    main()
