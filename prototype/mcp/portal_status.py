"""Read term status from the approval portal's database.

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


def load():
    """{term id: row}, or None if the portal cannot be read."""
    try:
        with connect() as conn:
            return {row["id"]: row for row in conn.execute(QUERY)}
    except psycopg.Error as error:
        logging.warning("approval portal not readable: %s", type(error).__name__)
        return None
