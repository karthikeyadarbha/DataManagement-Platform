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


# Mappings of source columns and flows between systems have their own queries.
ITEMS_QUERY = ("SELECT id, statement, approved, state, open_question, owner FROM items"
               " WHERE id NOT LIKE 'mapping:%' AND id NOT LIKE 'flow:%'")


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


MAPPINGS_QUERY = """
    SELECT id, element, approved_element, state FROM items
    WHERE id LIKE 'mapping:%'
"""
SCAN_QUERY = """
    SELECT source_id AS id, source_id, name, row_count, columns, problem
    FROM source_scans WHERE run_at = (SELECT max(run_at) FROM source_scans)
    ORDER BY source_scans.id
"""


FLOWS_QUERY = """
    SELECT id, state, flow, approved_flow FROM items
    WHERE id LIKE 'flow:%' ORDER BY id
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


def load_flows():
    """{item id: row} for the flows between systems, or None."""
    return _rows(FLOWS_QUERY)


def load_sources():
    """(mappings, latest scan) for the gap report, or None. Names and counts only."""
    mappings, scan = _rows(MAPPINGS_QUERY), _rows(SCAN_QUERY)
    if mappings is None or scan is None:
        return None
    rows = []
    for item_id, row in mappings.items():
        source_id, column = item_id.split(":", 1)[1].split(".", 1)
        rows.append({"source_id": source_id, "column": column,
                     "element": row["element"],
                     "approved_element": row["approved_element"],
                     "state": row["state"]})
    return rows, list(scan.values())
