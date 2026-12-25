"""The review and approval web portal."""

import os
import secrets
import sys
from functools import wraps
from pathlib import Path

import yaml
from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   session, url_for)

import store

HERE = Path(__file__).resolve().parent


def create_app(connect=store.connect):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ["SECRET_KEY"],
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE") == "1",
        PERMANENT_SESSION_LIFETIME=8 * 3600,
        MAX_CONTENT_LENGTH=64 * 1024,
    )
    model_dir = Path(os.environ.get("MODEL_DIR", HERE.parent / "model"))
    rules_dir = Path(os.environ.get("RULES_DIR", HERE.parent / "rules"))
    checks_path = Path(os.environ.get("CHECKS_PATH", HERE.parent / "checks" / "checks.py"))
    contract_path = Path(os.environ.get(
        "CONTRACT_PATH", HERE.parent / "contract" / "customer.odcs.yaml"))

    register_path = Path(os.environ.get(
        "REGISTER_PATH", HERE.parent / "assessment" / "sources.yaml"))

    sys.path.append(str(model_dir))  # the gap report is shared with the assistant
    import cde_view
    import gap_report
    import lineage
    import quality_coverage

    def db():
        if "db" not in g:
            g.db = connect()
        return g.db

    @app.teardown_appcontext
    def close(_error):
        if "db" in g:
            g.db.close()

    def csrf_token():
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)
        return session["csrf"]

    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.before_request
    def guard():
        if request.method == "POST":
            sent = request.form.get("csrf", "")
            if not secrets.compare_digest(sent, session.get("csrf", "") or "-"):
                abort(400, "The form expired. Go back, reload and try again.")
        g.user = None
        if "username" in session:
            g.user = store.find_user(db(), session["username"])

    @app.after_request
    def headers(response):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; form-action 'self'")
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        return response

    def signed_in(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                return redirect(url_for("login"))
            return view(*args, **kwargs)
        return wrapped

    def find_term(term_id):
        term = store.term(db(), term_id)
        if term is None:
            abort(404)
        return term

    def act(term_id, message, action, *args):
        """Run a change, then show the term with the outcome."""
        try:
            action(db(), g.user, *args)
            flash(message, "ok")
        except store.Refused as refused:
            flash(str(refused), "bad")
        except store.Forbidden as forbidden:
            abort(403, str(forbidden))
        return redirect(url_for("show_term", term_id=term_id))

    def seen_version():
        return request.form.get("version", type=int)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            username = request.form.get("username", "").strip().lower()
            user = store.authenticate(
                db(), username, request.form.get("password", ""))
            if user:
                session.clear()
                session.permanent = True
                session["username"] = user["username"]
                return redirect(url_for("glossary"))
            # For whoever runs the portal. Never log the password.
            app.logger.warning(
                "sign-in failed: user %r %s", username[:40],
                "exists, password did not match"
                if store.find_user(db(), username) else "does not exist")
            flash("The user name or password is wrong.", "bad")
        return render_template("login.html")

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.get("/")
    @signed_in
    def glossary():
        status = request.args.get("status", "")
        owner = request.args.get("owner", "")
        rows = store.terms(db())
        owners = sorted({row["owner"] for row in rows})
        approved = sum(row["status"] == "approved" for row in rows)
        shown = [r for r in rows
                 if status in ("", r["status"]) and owner in ("", r["owner"])]
        return render_template(
            "glossary.html", terms=shown, owners=owners, status=status,
            owner=owner, approved=approved, total=len(rows))

    @app.get("/terms/<term_id>")
    @signed_in
    def show_term(term_id):
        term = find_term(term_id)
        history = store.proposals(db(), term_id)
        open_proposal = next((p for p in history if p["state"] == "open"), None)
        names = {t["id"]: t["name"] for t in store.terms(db())}
        question = (store.question(db(), term["open_question"])
                    if term["open_question"] is not None else None)
        return render_template(
            "term.html", term=term, proposals=history, open=open_proposal,
            comments=store.comments(db(), term_id), names=names,
            question=question,
            can_decide=(g.user["role"] == "approver"
                        and g.user["owner_role"] == term["owner"]))

    @app.post("/terms/<term_id>/propose")
    @signed_in
    def propose(term_id):
        find_term(term_id)
        return act(term_id, "Proposal submitted.", store.propose, term_id,
                   request.form.get("definition"), request.form.get("reason"),
                   seen_version())

    @app.post("/terms/<term_id>/approve")
    @signed_in
    def approve(term_id):
        find_term(term_id)
        return act(term_id, "Term approved.", store.approve_as_is, term_id,
                   request.form.get("reason"), seen_version())

    @app.post("/terms/<term_id>/answer")
    @signed_in
    def answer(term_id):
        find_term(term_id)
        return act(term_id, "Answer recorded.", store.answer_question, term_id,
                   request.form.get("answer"))

    @app.post("/terms/<term_id>/comment")
    @signed_in
    def comment(term_id):
        find_term(term_id)
        return act(term_id, "Comment added.", store.add_comment, term_id,
                   request.form.get("body"))

    @app.post("/terms/<term_id>/proposals/<int:proposal_id>")
    @signed_in
    def decide(term_id, proposal_id):
        find_term(term_id)
        if not any(p["id"] == proposal_id
                   for p in store.proposals(db(), term_id)):
            abort(404)
        return act(term_id, "Decision recorded.", store.decide, proposal_id,
                   request.form.get("decision"), request.form.get("reason"))

    # --- concepts, relations and rules ------------------------------------

    def find_item(item_id):
        item = store.item(db(), item_id)
        if item is None:
            abort(404)
        return item

    def act_on_item(item_id, message, action, *args):
        find_item(item_id)
        try:
            action(db(), g.user, item_id, *args, seen_version())
            flash(message, "ok")
        except store.Refused as refused:
            flash(str(refused), "bad")
        except store.Forbidden as forbidden:
            abort(403, str(forbidden))
        return redirect(url_for("show_item", item_id=item_id))

    @app.get("/review")
    @signed_in
    def review():
        kind = request.args.get("kind", "")
        state = request.args.get("state", "")
        rows = store.items(db())
        shown = [r for r in rows
                 if kind in ("", r["kind"]) and state in ("", r["state"])]
        return render_template(
            "review.html", items=shown, kind=kind, state=state,
            kinds=sorted({r["kind"] for r in rows}),
            approved=sum(r["approved"] is not None for r in rows),
            total=len(rows))

    @app.get("/review/<item_id>")
    @signed_in
    def show_item(item_id):
        item = find_item(item_id)
        question = (store.question(db(), item["open_question"])
                    if item["open_question"] is not None else None)
        # Approvals made straight into the log, outside this review.
        outside = []
        if item["kind"] == "quality rule":
            outside = db().execute(
                "SELECT * FROM log WHERE action = 'approved rule'"
                " AND detail LIKE %s ORDER BY id",
                (item_id.split(":", 1)[1] + ":%",)).fetchall()
        check = (store.latest_checks(db()).get(item_id.split(":", 1)[1])
                 if item["kind"] == "quality rule" else None)
        elements = (store.elements(db()).values()
                    if item["kind"] == "mapping" else [])
        fields, scanned = [], None
        if item["kind"] == "flow":
            fields = fields_of(item["flow"]["to"])
            scanned = scanned_columns(item["flow"]["from"])
        return render_template(
            "item.html", item=item, question=question, outside=outside,
            elements=elements, fields=fields, scanned=scanned, uses=lineage.USES,
            check=check,
            owners=store.owner_roles(db()),
            can_decide=(g.user["role"] == "approver"
                        and g.user["owner_role"] == item["owner"]))

    @app.post("/review/<item_id>/submit")
    @signed_in
    def submit_item(item_id):
        return act_on_item(item_id, "Sent to the owner.", store.submit_item,
                           request.form.get("statement"),
                           request.form.get("owner"), request.form.get("note"))

    @app.post("/review/<item_id>/map")
    @signed_in
    def map_item(item_id):
        return act_on_item(item_id, "Sent to the owner.", store.submit_mapping,
                           request.form.get("element"), request.form.get("note"))

    def scanned_columns(source_id):
        """The source's column names in the last scan, or None if not scanned."""
        return next(([c["name"] for c in s["columns"]]
                     for s in store.latest_scan(db())
                     if s["source_id"] == source_id and not s["problem"]), None)

    def one_line(name):
        return " ".join(request.form.get(name, "").split())

    def fields_of(target):
        """The fields a flow into this system may name; None if any name."""
        systems, _, fields = lineage.read(register_path, contract_path)
        return fields if target in lineage.holders(systems) else None

    def flow_lines():
        return [
            {"column": column.strip(), "into": into.strip(), "use": use,
             "rule": " ".join(rule.split())}
            for column, into, use, rule in zip(
                *(request.form.getlist(n) for n in ("column", "into", "use", "rule")))]

    def read_flow(source, target, names):
        """The flow on the form, or ValueError if it does not add up."""
        lines = [l for l in flow_lines() if l["column"]]  # others are left out
        lineage.check_columns(lines, fields_of(target), scanned_columns(source))
        how, frequency = one_line("how"), one_line("frequency")
        if not how or not frequency:
            raise ValueError("say how the data is sent and how often")
        return lineage.flow(source, target, names, how, frequency, lines)

    def systems_and_flows():
        systems = lineage.read(register_path, contract_path)[0]
        return lineage.known_systems(systems, store.flows(db()))

    def chosen_system(end, known):
        """(ID, name) of the system picked from the list or named on the form."""
        picked, named = one_line(end), one_line(f"new_{end}")
        side = "sends" if end == "source" else "receives"
        if picked and named:
            raise ValueError(f"for the system that {side}, pick one or name one,"
                             " not both")
        if picked:
            if picked not in known:
                raise ValueError(f"{picked} is not a known system")
            return picked, known[picked]["name"]
        if not named:
            raise ValueError(f"say which system {side}")
        new_id = lineage.system_id(named)
        if not new_id or len(named) > 80:
            raise ValueError("give the system a name of up to 80 characters")
        for system, entry in known.items():
            if new_id in (system, lineage.system_id(entry["name"])):
                raise ValueError(f"{entry['name']} is already in the list")
        return new_id, named

    @app.route("/flows/new", methods=["GET", "POST"])
    @signed_in
    def new_flow():
        if g.user["role"] != "steward":
            abort(403, "Only a steward can add a flow.")
        known = systems_and_flows()
        if request.method == "POST":
            try:
                source, source_name = chosen_system("source", known)
                target, target_name = chosen_system("target", known)
                if source == target:
                    raise ValueError("a flow joins two different systems")
                found = read_flow(source, target,
                                  {source: source_name, target: target_name})
                owner = known.get(source, {}).get("owner")
                basis_of_owner = "Owns the sending system."
                if owner is None:
                    owner = request.form.get("owner", "")
                    basis_of_owner = ("Chosen by the steward for a system not in"
                                      " the source register.")
                item_id = store.add_flow(
                    db(), g.user, found, lineage.wording(found), owner,
                    basis_of_owner, one_line("basis"), request.form.get("note"))
            except (ValueError, store.Refused) as problem:
                message = str(problem).rstrip(".")
                flash(f"Not added: {message}.", "bad")
            else:
                flash("Added and sent to the owner.", "ok")
                return redirect(url_for("show_item", item_id=item_id))
        lines = flow_lines()
        return render_template(
            "flow_new.html", known=known, form=request.form,
            owners=store.owner_roles(db()), uses=lineage.USES,
            lines=lines + [{}] * (10 - len(lines)),
            published=lineage.read(register_path, contract_path)[2],
            columns=sorted({c["name"] for s in store.latest_scan(db())
                            for c in s["columns"]}))

    @app.post("/review/<item_id>/flow")
    @signed_in
    def check_flow(item_id):
        item = find_item(item_id)
        if item["kind"] != "flow":
            abort(404)
        current = item["flow"]
        try:
            found = read_flow(
                current["from"], current["to"],
                {current["from"]: current["from_name"],
                 current["to"]: current["to_name"]})
        except ValueError as problem:
            flash(f"Not sent: {problem}.", "bad")
            return redirect(url_for("show_item", item_id=item_id))
        if "basis" in current:  # added in the portal
            found["basis"] = current["basis"]
        return act_on_item(item_id, "Sent to the owner.", store.submit_flow,
                           found, lineage.wording(found), request.form.get("note"))

    @app.post("/review/<item_id>/reject")
    @signed_in
    def reject_item(item_id):
        return act_on_item(item_id, "Draft rejected.", store.reject_item,
                           request.form.get("reason"))

    @app.post("/review/<item_id>/decide")
    @signed_in
    def decide_item(item_id):
        return act_on_item(item_id, "Decision recorded.", store.decide_item,
                           request.form.get("decision"),
                           request.form.get("reason"))

    @app.post("/review/<item_id>/answer")
    @signed_in
    def answer_item(item_id):
        return act_on_item(item_id, "Answer recorded.",
                           store.answer_item_question,
                           request.form.get("answer"))

    @app.get("/checks")
    @signed_in
    def checks():
        owners = {i["id"].split(":", 1)[1]: i for i in store.items(db())
                  if i["kind"] == "quality rule"}
        return render_template(
            "checks.html", results=store.latest_checks(db()).values(),
            rules=owners, incidents=store.incidents(db()))

    @app.get("/sources")
    @signed_in
    def sources():
        return render_template("sources.html", sources=store.latest_scan(db()),
                               mappings=store.mappings(db()))

    @app.get("/lineage")
    @signed_in
    def show_lineage():
        scan = store.latest_scan(db())
        return render_template(
            "lineage.html", scanned=bool(scan), lineage=lineage.build(
                *lineage.read(register_path, contract_path), scan,
                store.mappings(db()), store.terms(db()), store.flows(db())))

    @app.get("/quality")
    @signed_in
    def show_quality():
        import yaml
        contract = yaml.safe_load(contract_path.read_text(encoding="utf-8"))
        coverage = quality_coverage.build(
            contract, quality_coverage.read_rules(rules_dir),
            quality_coverage.program_checks(checks_path))
        states = {i["id"].split(":", 1)[1]: i["state"] for i in store.items(db())
                  if i["kind"] == "quality rule"}
        return render_template("quality.html", coverage=coverage, states=states)

    def cde_entries():
        """Every critical data element, from what the portal already keeps."""
        contract = yaml.safe_load(contract_path.read_text(encoding="utf-8"))
        facts = quality_coverage.field_facts(contract)
        coverage = quality_coverage.build(
            contract, quality_coverage.read_rules(rules_dir),
            quality_coverage.program_checks(checks_path))
        scan, mapped = store.latest_scan(db()), store.mappings(db())
        terms = store.terms(db())
        view = lineage.build(*lineage.read(register_path, contract_path), scan,
                             mapped, terms, store.flows(db()))
        states = {i["id"].split(":", 1)[1]: i["state"] for i in store.items(db())
                  if i["kind"] == "quality rule"}
        return cde_view.build(
            terms, gap_report.build(*store.gap_inputs(db())), view, coverage,
            store.latest_checks(db()), states, store.incidents(db()), facts)

    @app.get("/cde")
    @signed_in
    def cde_list():
        entries = cde_entries()
        owner = request.args.get("owner", "")
        owners = sorted({e["owner"] for e in entries})
        shown = [e for e in entries if owner in ("", e["owner"])]
        return render_template(
            "cde_list.html", entries=shown, owners=owners, owner=owner,
            total=len(entries),
            defined=sum(e["term_status"] == "approved" for e in entries),
            sourced=sum(bool(e["sources"]["approved"]) for e in entries))

    @app.get("/cde/<cde_id>")
    @signed_in
    def show_cde(cde_id):
        entry = next((e for e in cde_entries() if e["id"] == cde_id), None)
        if entry is None:
            abort(404)
        return render_template("cde.html", e=entry)

    @app.get("/gaps")
    @signed_in
    def gaps():
        """The gap report moved into the critical data element pages."""
        return redirect(url_for("cde_list"), code=301)

    @app.get("/queue")
    @signed_in
    def queue():
        rows = store.terms(db())
        proposals, waiting = [], []
        if g.user["role"] == "approver":
            mine = [r for r in rows if r["owner"] == g.user["owner_role"]]
            proposals = [r for r in mine if r["open_proposal"]]
            waiting = [r for r in mine
                       if r["status"] == "proposed" and not r["open_proposal"]]
        elif g.user["role"] == "steward":
            proposals = [r for r in rows if r["open_proposal"]]
        drafts = []
        if g.user["role"] == "approver":
            drafts = [i for i in store.items(db())
                      if i["state"] == "submitted"
                      and i["owner"] == g.user["owner_role"]]
        elif g.user["role"] == "steward":
            drafts = [i for i in store.items(db()) if i["state"] == "drafted"]
        return render_template("queue.html", proposals=proposals,
                               waiting=waiting, drafts=drafts)

    @app.get("/model")
    @signed_in
    def model():
        def load(path):
            return yaml.safe_load(path.read_text(encoding="utf-8"))
        return render_template(
            "model.html", model=load(model_dir / "customer.model.yaml"),
            contract=load(contract_path))

    @app.get("/log")
    @signed_in
    def log():
        try:
            entries = store.log_entries(db(), g.user)
        except store.Forbidden as forbidden:
            abort(403, str(forbidden))
        return render_template("log.html", entries=entries)

    return app
