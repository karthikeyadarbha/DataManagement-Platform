"""Set up the portal's database and manage users. Needs the owner password.

  python manage.py init          create tables, app user, load the glossary once
  python manage.py demo-users    made-up users, password DEMO_PASSWORD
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
MIN_PASSWORD = 12

DEMO_USERS = [
    ("viewer", "viewer", None),
    ("steward", "steward", None),
    ("approver-client", "approver", "Head of commercial client data"),
    ("approver-coverage", "approver", "Head of commercial coverage"),
    ("approver-lending", "approver", "Head of commercial lending"),
    ("approver-deposits", "approver", "Head of deposits"),
    ("approver-trade", "approver", "Head of trade finance"),
    ("approver-reference", "approver", "Reference data steward"),
    ("approver-data", "approver", "Data management lead"),
]

GRANTS = """
GRANT SELECT ON users, questions TO workflow_app;
GRANT SELECT, UPDATE ON terms TO workflow_app;
GRANT SELECT, INSERT, UPDATE ON proposals TO workflow_app;
GRANT SELECT, INSERT ON comments, log TO workflow_app;
GRANT USAGE ON SEQUENCE proposals_id_seq, comments_id_seq, log_id_seq TO workflow_app;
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
        conn.execute(
            "INSERT INTO terms (id, position, name, definition, owner, status,"
            " cde, fields, related, open_question, history)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (term["id"], position, term["name"], term["definition"],
             term["owner"], term["status"], term.get("cde"),
             Jsonb(term.get("fields", [])), Jsonb(term.get("related", [])),
             term.get("open_question"), Jsonb(term.get("history", []))),
        )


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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init")
    commands.add_parser("demo-users")
    commands.add_parser("export")
    new = commands.add_parser("add-user")
    new.add_argument("username")
    new.add_argument("--role", required=True,
                     choices=["viewer", "steward", "approver"])
    new.add_argument("--owner", help="owner role, for approvers")
    args = parser.parse_args(argv)

    with owner_connection() as conn:
        if args.command == "init":
            print("Glossary loaded." if init(conn) else "Database already set up.")
        elif args.command == "demo-users":
            password = os.environ.get("DEMO_PASSWORD", "")
            for username, role, owner in DEMO_USERS:
                add_user(conn, username, role, owner, password)
                print(f"{username:20} {role:9} {owner or ''}")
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
