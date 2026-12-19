"""Read term and review status from the approval portal's database.

The database user can only SELECT a few columns (see setup.py).
"""

import logging
import os

import psycopg
from psycopg.rows import dict_row

QUERY = """
    SELECT t.id, t.name, t.definition, t.owner, t.status, t.open_question,
           EXISTS (SELECT 1 FROM proposals p
                   WHERE p.term_id = t.id AND p.state = 'open') AS change_pending
    FROM terms t
"""


def connect(**overrides):
    settings = dict(
        host=os.environ.get("PORTAL_DB_HOST", "127.0.0.1"),
        port=int(os.environ.get("PORTAL_DB_PORT", "5434")),
        dbname="workflow",
        user="gov_mcp",
        password=os.environ.get("PORTAL_DB_PASSWORD", ""),
        connect_timeout=3,
    )
    settings.update(overrides)
    return psycopg.connect(row_factory=dict_row, **settings)


ITEMS_QUERY = "SELECT id, statement, approved, state, open_question, owner FROM items"


def _rows(query):
    try:
        with connect() as conn:
            return {row["id"]: row for row in conn.execute(query)}
    except psycopg.Error as error:
        logging.warning("approval portal not readable: %s", type(error).__name__)
        return None


CHECKS_QUERY = """
    SELECT DISTINCT ON (rule_id) rule_id AS id, run_at, outcome, counts, detail,
           tests, not_tested
    FROM check_results ORDER BY rule_id, check_results.id DESC
"""


def load():
    """{term id: row}, or None if the portal cannot be read."""
    return _rows(QUERY)


def load_items():
    """{item id: row} for concepts, relations and rules, or None."""
    return _rows(ITEMS_QUERY)


def load_checks():
    """{rule id: the last result of its check}, or None."""
    return _rows(CHECKS_QUERY)
