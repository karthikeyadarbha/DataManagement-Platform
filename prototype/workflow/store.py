"""Data access and the approval rules.

Every rule about who may do what is enforced here, on the server. The screens
only hide what would be refused anyway.
"""

import hashlib
import hmac
import os
import secrets
from datetime import date

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

ITERATIONS = 600_000


class Forbidden(Exception):
    """The user's role does not allow this."""


class Refused(Exception):
    """The role allows it, but the current state does not."""


def connect(user="workflow_app", password=None, dbname=None):
    return psycopg.connect(
        host=os.environ.get("DB_HOST", "127.0.0.1"),
        port=int(os.environ.get("DB_PORT", "5432")),
        dbname=dbname or os.environ.get("DB_NAME", "workflow"),
        user=user,
        password=password or os.environ["APP_DB_PASSWORD"],
        row_factory=dict_row,
        autocommit=True,
    )


def hash_password(password, iterations=ITERATIONS):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    return f"pbkdf2${iterations}${salt.hex()}${digest.hex()}"


def password_matches(password, stored):
    _, iterations, salt, digest = stored.split("$")
    found = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(salt), int(iterations)
    )
    return hmac.compare_digest(found.hex(), digest)


_DUMMY_HASH = hash_password("not-a-real-password")


def authenticate(conn, username, password):
    user = find_user(conn, username)
    if user and user["role"] == "drafter":
        user = None  # the model's account: it never signs in
    # Hash even for an unknown name, so timing does not reveal who exists.
    matches = password_matches(
        password, user["password_hash"] if user else _DUMMY_HASH
    )
    return user if user and matches else None


def find_user(conn, username):
    return conn.execute(
        "SELECT * FROM users WHERE username = %s", (username,)
    ).fetchone()


def _log(conn, user, action, term_id=None, detail="", item_id=None):
    conn.execute(
        "INSERT INTO log (username, action, term_id, detail, item_id)"
        " VALUES (%s, %s, %s, %s, %s)",
        (user["username"], action, term_id, detail, item_id),
    )


def _require_role(user, *roles):
    if user["role"] not in roles:
        raise Forbidden(f"A {user['role']} cannot do this.")


def _require_owner(user, term):
    _require_role(user, "approver")
    if user["owner_role"] != term["owner"]:
        raise Forbidden(f"Only an approver for '{term['owner']}' can decide this.")


def _text(value, what):
    value = (value or "").strip()
    if not value:
        raise Refused(f"Enter {what}.")
    if len(value) > 4000:
        raise Refused(f"Keep {what} under 4,000 characters.")
    return value


def terms(conn):
    return conn.execute(
        "SELECT t.*, p.id AS open_proposal FROM terms t"
        " LEFT JOIN proposals p ON p.term_id = t.id AND p.state = 'open'"
        " ORDER BY t.position"
    ).fetchall()


def term(conn, term_id, lock=False):
    query = "SELECT * FROM terms WHERE id = %s"
    if lock:
        query += " FOR UPDATE"
    return conn.execute(query, (term_id,)).fetchone()


def proposals(conn, term_id):
    return conn.execute(
        "SELECT * FROM proposals WHERE term_id = %s ORDER BY id DESC", (term_id,)
    ).fetchall()


def comments(conn, term_id):
    return conn.execute(
        "SELECT * FROM comments WHERE term_id = %s ORDER BY id", (term_id,)
    ).fetchall()


def question(conn, question_id):
    return conn.execute(
        "SELECT * FROM questions WHERE id = %s", (question_id,)
    ).fetchone()


def log_entries(conn, user):
    _require_role(user, "steward", "approver")
    return conn.execute("SELECT * FROM log ORDER BY id DESC LIMIT 500").fetchall()


def add_comment(conn, user, term_id, body):
    _require_role(user, "steward", "approver")
    body = _text(body, "a comment")
    with conn.transaction():
        conn.execute(
            "INSERT INTO comments (term_id, author, body) VALUES (%s, %s, %s)",
            (term_id, user["username"], body),
        )
        _log(conn, user, "commented", term_id)


def propose(conn, user, term_id, new_definition, reason, seen_version):
    _require_role(user, "steward")
    new_definition = _text(new_definition, "the new definition")
    reason = _text(reason, "a reason")
    with conn.transaction():
        current = term(conn, term_id, lock=True)
        if current["version"] != seen_version:
            raise Refused("The term changed while you were editing. Check it again.")
        if new_definition == current["definition"]:
            raise Refused("The definition has not changed.")
        try:
            with conn.transaction():
                row = conn.execute(
                    "INSERT INTO proposals (term_id, base_version, old_definition,"
                    " new_definition, reason, proposed_by)"
                    " VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
                    (term_id, current["version"], current["definition"],
                     new_definition, reason, user["username"]),
                ).fetchone()
        except psycopg.errors.UniqueViolation:
            raise Refused("This term already has an open proposal.")
        _log(conn, user, "proposed", term_id, reason)
    return row["id"]


def _mark_approved(conn, user, current, definition, reason):
    if current["open_question"] is not None:
        raise Refused(
            f"This term waits on open question {current['open_question']}."
            " Record the answer first."
        )
    history = current["history"] + [
        {
            "date": date.today().isoformat(),
            "by": user["username"],
            "decision": "approved",
            "reason": reason,
        }
    ]
    conn.execute(
        "UPDATE terms SET definition = %s, status = 'approved', history = %s,"
        " version = version + 1 WHERE id = %s",
        (definition, Jsonb(history), current["id"]),
    )


def approve_as_is(conn, user, term_id, reason, seen_version):
    reason = (reason or "").strip()
    with conn.transaction():
        current = term(conn, term_id, lock=True)
        _require_owner(user, current)
        if current["version"] != seen_version:
            raise Refused("The term changed since you opened it. Check it again.")
        if current["status"] == "approved":
            raise Refused("This term is already approved.")
        if conn.execute(
            "SELECT 1 FROM proposals WHERE term_id = %s AND state = 'open'",
            (term_id,),
        ).fetchone():
            raise Refused("Decide the open proposal first.")
        _mark_approved(conn, user, current, current["definition"], reason)
        _log(conn, user, "approved", term_id, reason)


def decide(conn, user, proposal_id, decision, reason):
    """decision is approve, reject or return."""
    states = {"approve": "approved", "reject": "rejected", "return": "returned"}
    if decision not in states:
        raise Refused("Unknown decision.")
    reason = (reason or "").strip()
    with conn.transaction():
        proposal = conn.execute(
            "SELECT * FROM proposals WHERE id = %s FOR UPDATE", (proposal_id,)
        ).fetchone()
        if proposal is None:
            raise Refused("No such proposal.")
        current = term(conn, proposal["term_id"], lock=True)
        _require_owner(user, current)
        if proposal["proposed_by"] == user["username"]:
            raise Forbidden("You cannot decide on your own proposal.")
        if proposal["state"] != "open":
            raise Refused("This proposal has already been decided.")
        if decision == "approve":
            if current["version"] != proposal["base_version"]:
                raise Refused(
                    "The term changed after this was proposed. Return it instead."
                )
            _mark_approved(
                conn, user, current, proposal["new_definition"], reason
            )
        else:
            reason = _text(reason, "a reason")
        conn.execute(
            "UPDATE proposals SET state = %s, decided_by = %s, decided_at = now(),"
            " decision_reason = %s WHERE id = %s",
            (states[decision], user["username"], reason, proposal_id),
        )
        _log(conn, user, states[decision], current["id"], reason)


def answer_question(conn, user, term_id, answer):
    """The term's approver records the answer that was blocking this term."""
    with conn.transaction():
        current = term(conn, term_id, lock=True)
        _require_owner(user, current)
        if current["open_question"] is None:
            raise Refused("This term has no open question.")
        answer = _text(answer, "the answer")
        number = current["open_question"]
        conn.execute(
            "UPDATE terms SET open_question = NULL, version = version + 1"
            " WHERE id = %s",
            (term_id,),
        )
        conn.execute(
            "INSERT INTO comments (term_id, author, body) VALUES (%s, %s, %s)",
            (term_id, user["username"], f"Answer to open question {number}: {answer}"),
        )
        _log(conn, user, "answered question", term_id, f"{number}: {answer}")


def export_glossary(conn):
    """The glossary in the shape of customer.glossary.yaml."""
    exported = []
    for row in terms(conn):
        item = {
            key: row[key]
            for key in ("id", "name", "definition", "owner", "status")
        }
        for key in ("cde", "fields", "related", "open_question", "history"):
            if row[key] not in (None, []) or key == "fields":
                item[key] = row[key]
        exported.append(item)
    return {"glossary": "customer", "version": "0.2.0", "terms": exported}


# --- concepts, relations and rules ----------------------------------------
# drafted (by the model) -> submitted (by a steward) -> approved (by the owner).
# The owner can send it back; either of them can reject it.

def items(conn):
    return conn.execute(
        "SELECT * FROM items ORDER BY first_batch DESC, position"
    ).fetchall()


def item(conn, item_id, lock=False):
    query = "SELECT * FROM items WHERE id = %s"
    if lock:
        query += " FOR UPDATE"
    return conn.execute(query, (item_id,)).fetchone()


def incidents(conn):
    """Open incidents first, newest first."""
    return conn.execute(
        "SELECT * FROM dq_incidents ORDER BY (state = 'open') DESC, id DESC").fetchall()


def latest_checks(conn):
    """The last result of each rule's check, by rule ID."""
    rows = conn.execute(
        "SELECT DISTINCT ON (rule_id) * FROM check_results"
        " ORDER BY rule_id, id DESC").fetchall()
    return {row["rule_id"]: row for row in rows}


def latest_scan(conn):
    """Every source as the last run of the scan found it."""
    return conn.execute(
        "SELECT * FROM source_scans WHERE run_at ="
        " (SELECT max(run_at) FROM source_scans) ORDER BY id").fetchall()


def owner_roles(conn):
    return [r["owner_role"] for r in conn.execute(
        "SELECT DISTINCT owner_role FROM users WHERE role = 'approver'"
        " ORDER BY owner_role")]


def _locked_item(conn, item_id, seen_version):
    current = item(conn, item_id, lock=True)
    if current is None:
        raise Refused("No such item.")
    if current["version"] != seen_version:
        raise Refused("The item changed since you opened it. Check it again.")
    return current


def _save_item(conn, user, current, action, reason, **changes):
    """Write the change, its place in the item's history and the log entry."""
    changes["history"] = Jsonb(current["history"] + [{
        "date": date.today().isoformat(), "by": user["username"],
        "decision": action, "reason": reason,
    }])
    for name in ("rejected", "flow", "approved_flow"):
        if changes.get(name) is not None:
            changes[name] = Jsonb(changes[name])
    columns = ", ".join(f"{name} = %s" for name in changes)
    conn.execute(
        f"UPDATE items SET {columns}, version = version + 1 WHERE id = %s",
        (*changes.values(), current["id"]),
    )
    _log(conn, user, action, detail=reason, item_id=current["id"])


def submit_item(conn, user, item_id, statement, owner, note, seen_version):
    """A steward has checked the draft, and may have corrected it."""
    _require_role(user, "steward")
    statement = _text((statement or "").replace("\r\n", "\n"), "the wording")
    if item_id.startswith(MAPPING):
        raise Refused("Choose the element for a mapping.")
    if item_id.startswith(FLOW):
        raise Refused("Change the columns of a flow, not its wording.")
    note = (note or "").strip()
    with conn.transaction():
        current = _locked_item(conn, item_id, seen_version)
        if current["state"] == "submitted":
            raise Refused("This item is already waiting for its owner.")
        if statement == current["approved"]:
            raise Refused("This wording is already approved.")
        if current["state"] != "drafted" and statement == current["statement"]:
            raise Refused("The wording has not changed.")
        if owner not in owner_roles(conn):
            raise Refused("Choose an owner role that has an approver.")
        corrected = statement != current["statement"]
        _save_item(
            conn, user, current,
            "corrected and submitted" if corrected else "checked and submitted",
            note, statement=statement, owner=owner, state="submitted",
            checked_by=user["username"])


def _refuse_wording(conn, user, current, reason):
    """Remember a rejected wording. Anything approved before stays in force."""
    refused = [w for w in (current["statement"], current["drafted"])
               if w != current["approved"]]
    changes = {"rejected": current["rejected"] + refused, "state": "rejected"}
    if current["approved"] is not None:
        changes.update(state="approved", statement=current["approved"],
                       element=current["approved_element"],
                       flow=current["approved_flow"])
    _save_item(conn, user, current, "rejected", reason, **changes)


def reject_item(conn, user, item_id, reason, seen_version):
    """A steward turns down a draft before it reaches the owner."""
    _require_role(user, "steward")
    reason = _text(reason, "a reason")
    with conn.transaction():
        current = _locked_item(conn, item_id, seen_version)
        if current["state"] != "drafted":
            raise Refused("Only a draft that is waiting for a check can be rejected.")
        _refuse_wording(conn, user, current, reason)


def decide_item(conn, user, item_id, decision, reason, seen_version):
    """The owner's decision: approve, return or reject."""
    if decision not in ("approve", "return", "reject"):
        raise Refused("Unknown decision.")
    reason = (reason or "").strip()
    with conn.transaction():
        current = _locked_item(conn, item_id, seen_version)
        _require_owner(user, current)
        if current["state"] != "submitted":
            raise Refused("A steward has to check and submit this first.")
        if current["checked_by"] == user["username"]:
            raise Forbidden("You cannot decide on your own submission.")
        if decision == "approve":
            if current["open_question"] is not None:
                raise Refused(
                    f"This item waits on open question {current['open_question']}."
                    " Record the answer first.")
            _save_item(conn, user, current, "approved", reason,
                       state="approved", approved=current["statement"],
                       approved_element=current["element"],
                       approved_flow=current["flow"])
        elif decision == "return":
            _save_item(conn, user, current, "returned",
                       _text(reason, "a reason"), state="drafted")
        else:
            _refuse_wording(conn, user, current, _text(reason, "a reason"))


# --- flows between systems ---------------------------------------------------

FLOW = "flow:"


def flows(conn):
    return conn.execute(
        "SELECT * FROM items WHERE kind = 'flow' ORDER BY position, id").fetchall()


def submit_flow(conn, user, item_id, found, statement, note, seen_version):
    """A steward has checked a flow, and may have changed its lines.

    The caller has checked `found` against the contract and the scan, and
    worded it.
    """
    _require_role(user, "steward")
    note = (note or "").strip()
    statement = _text(statement, "the flow")
    with conn.transaction():
        current = _locked_item(conn, item_id, seen_version)
        if current["kind"] != "flow":
            raise Refused("This item is not a flow.")
        if current["state"] == "submitted":
            raise Refused("This item is already waiting for its owner.")
        if statement == current["approved"]:
            raise Refused("This flow is already approved.")
        if current["state"] != "drafted" and statement == current["statement"]:
            raise Refused("The flow has not changed.")
        if current["owner"] not in owner_roles(conn):
            raise Refused("The system's owner role has no approver.")
        corrected = statement != current["statement"]
        _save_item(
            conn, user, current,
            "corrected and submitted" if corrected else "checked and submitted",
            note, statement=statement, flow=found, state="submitted",
            checked_by=user["username"])


def add_flow(conn, user, found, statement, owner, owner_basis, basis, note):
    """A steward records a flow that is not in the register. It goes to its owner.

    The caller has checked `found` against the contract and the scan, and
    worded it. Returns the new item's ID.
    """
    _require_role(user, "steward")
    note = (note or "").strip()
    basis = _text(basis, "how you know")
    statement = _text(statement, "the flow")
    item_id = f"{FLOW}{found['from']}.{found['to']}"
    with conn.transaction():
        if owner not in owner_roles(conn):
            raise Refused("Choose an owner role that has an approver.")
        evidence = [
            ["Source", f"Added in the portal by {user['username']}"],
            ["Basis", basis],
            ["Evidence", "Declared: someone says so. Nothing has been observed"
                         " in the data."]]
        history = [{"date": date.today().isoformat(), "by": user["username"],
                    "decision": "added and submitted", "reason": note}]
        stored = {**found, "basis": f"Added in the portal. {basis}"}
        try:
            with conn.transaction():
                conn.execute(
                    "INSERT INTO items (id, position, kind, title, statement,"
                    " drafted, evidence, owner, drafted_owner, owner_basis,"
                    " first_batch, state, checked_by, flow, history)"
                    " SELECT %s, coalesce(max(position), 0) + 1, 'flow', %s, %s,"
                    " %s, %s, %s, %s, %s, false, 'submitted', %s, %s, %s"
                    " FROM items",
                    (item_id,
                     f"Flow: {found['from_name']} to {found['to_name']}",
                     statement, statement, Jsonb(evidence), owner, owner,
                     owner_basis, user["username"], Jsonb(stored),
                     Jsonb(history)))
        except psycopg.errors.UniqueViolation:
            raise Refused("A flow between these two systems already exists."
                          " Open it from Review.")
        _log(conn, user, "added a flow", detail=note, item_id=item_id)
    return item_id


# --- mappings of source columns to critical data elements --------------------

MAPPING = "mapping:"
NO_ELEMENT = "none"


def elements(conn):
    """{CDE ID: term row} for the elements in the division register."""
    return {row["cde"]: row for row in conn.execute(
        "SELECT cde, name, definition, owner FROM terms"
        " WHERE cde LIKE 'CDE-%' ORDER BY cde")}


def mapping_id(source_id, column):
    return f"{MAPPING}{source_id}.{column}"


def mapping_wording(column, system, element_id, element_name=None):
    if element_id == NO_ELEMENT:
        return (f"Column {column} in the {system} holds no critical data element"
                " in the register.")
    return f"Column {column} in the {system} holds {element_id} {element_name}."


def mapping_owner(element, system_owner):
    """(owner role, why): the element's owner, or else the system's."""
    if element:
        return element["owner"], "Owns the element."
    return system_owner, "Owns the system, as no element is mapped."


def submit_mapping(conn, user, item_id, element_id, note, seen_version):
    """A steward has checked a mapping, and may have chosen another element."""
    _require_role(user, "steward")
    note = (note or "").strip()
    with conn.transaction():
        current = _locked_item(conn, item_id, seen_version)
        if current["kind"] != "mapping":
            raise Refused("This item is not a mapping.")
        if current["state"] == "submitted":
            raise Refused("This item is already waiting for its owner.")
        known = elements(conn)
        if element_id != NO_ELEMENT and element_id not in known:
            raise Refused("Choose an element from the list.")
        source_id, column = item_id[len(MAPPING):].split(".", 1)
        source = next((s for s in latest_scan(conn)
                       if s["source_id"] == source_id), None)
        if source is None:
            raise Refused("This source is no longer in the register.")
        element = known.get(element_id)
        statement = mapping_wording(column, source["name"], element_id,
                                    element and element["name"])
        if statement == current["approved"]:
            raise Refused("This mapping is already approved.")
        if current["state"] != "drafted" and statement == current["statement"]:
            raise Refused("The mapping has not changed.")
        owner, basis = mapping_owner(element, source["owner"])
        if owner not in owner_roles(conn):
            raise Refused("The element's owner role has no approver.")
        corrected = element_id != current["element"]
        _save_item(
            conn, user, current,
            "corrected and submitted" if corrected else "checked and submitted",
            note, statement=statement, element=element_id, owner=owner,
            owner_basis=basis, state="submitted", checked_by=user["username"])


def mappings(conn):
    """{(source ID, column): the mapping item}."""
    rows = conn.execute("SELECT * FROM items WHERE kind = 'mapping'").fetchall()
    return {tuple(row["id"][len(MAPPING):].split(".", 1)): row for row in rows}


def gap_inputs(conn):
    """(elements, mappings, latest scan) in the shape gap_report.build takes."""
    found = [{"id": cde, "name": row["name"], "owner": row["owner"]}
             for cde, row in elements(conn).items()]
    rows = [{"source_id": source, "column": column, "element": m["element"],
             "approved_element": m["approved_element"], "state": m["state"]}
            for (source, column), m in mappings(conn).items()]
    return found, rows, latest_scan(conn)


def answer_item_question(conn, user, item_id, answer, seen_version):
    with conn.transaction():
        current = _locked_item(conn, item_id, seen_version)
        _require_owner(user, current)
        if current["open_question"] is None:
            raise Refused("This item has no open question.")
        answer = _text(answer, "the answer")
        _save_item(conn, user, current, "answered question",
                   f"{current['open_question']}: {answer}", open_question=None)
