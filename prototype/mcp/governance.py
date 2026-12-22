"""Answer questions from the governance artefacts. Read only, metadata only.

Sources: glossary, information model, data contract, ontology and drafted rules
(YAML files), and the approval portal for the current status of terms, concepts,
relations and rules. Only what the portal shows as approved is ever called
approved, and only in the wording that was approved.
"""

import difflib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ontology"))
sys.path.insert(0, str(HERE.parent / "model"))

import build_ontology as ontology
import gap_report
import lineage
import review_items

REGISTER = HERE.parent / "assessment" / "sources.yaml"
CONTRACT = HERE.parent / "contract" / "customer.odcs.yaml"
PROPOSED = "proposed (not approved by any owner)"
NO_PORTAL = "unknown (the approval portal cannot be reached)"
NOTE = "Repeat each item's status, in these words, in your answer."
CHECKED = "not approved: checked by a steward, waiting for its owner"
REJECTED = "rejected (not approved)"
COUNTS = "counts: the rule was approved when the check ran"
TRIAL = "trial only, does not count: the rule was not approved when the check ran"


def waiting(number):
    return f"not approved: waiting on open question {number}"


# Said of the flow itself: a field's business term is approved separately.
FLOW_STATUS = {
    "not sent": "flow not approved: declared in the source register only",
    "drafted": "flow not approved: no steward has checked it",
    "submitted": "flow not approved: checked by a steward, waiting for the sending"
                 " system's owner",
    "approved": "flow approved by the sending system's owner, not confirmed from"
                " the data",
    "rejected": "flow rejected (not approved)",
}


def normal(text):
    return " ".join(str(text).lower().replace("-", " ").replace("_", " ").split())


class Governance:
    def __init__(self, portal, data=None, items=lambda: None, checks=lambda: None,
                 sources=lambda: None, flows=lambda: None):
        """portal() returns {term id: row} and items() {item id: row} for the
        concepts, relations and rules; None if the portal cannot be reached."""
        self.portal = portal
        self.item_rows = items
        self.check_rows = checks
        self.source_rows = sources
        self.flow_rows = flows
        self.data = data or ontology.load_inputs()
        errors = ontology.input_errors(self.data)
        if errors:
            raise ValueError("Broken references: " + "; ".join(errors))
        parts = ontology.build_graphs(self.data)
        self.graph = parts[0] + parts[1] + parts[2]
        self.namespace = self.data["concepts"]["namespace"]
        self.register = review_items.read(review_items.RULES)
        self.items = {
            item["id"]: item for item in review_items.build(
                self.data["concepts"],
                [self.register, review_items.read(review_items.STANDARDS)],
                review_items.read(review_items.OWNERS), self.data["glossary"])
        }
        self.terms = {t["id"]: t for t in self.data["glossary"]["terms"]}
        self.concepts = {c["id"]: c for c in self.data["concepts"]["concepts"]}
        self.questions = {q["id"]: q for q in self.data["model"]["open_questions"]}
        self.contract = {
            f"{table['name']}.{field['name']}": (table, field)
            for table in self.data["contract"]["schema"]
            for field in table["properties"]
        }
        self.fields = {
            f"{entity['name']}.{attribute['name']}": attribute
            for entity in self.data["model"]["entities"]
            for attribute in entity["attributes"]
        }
        self.gaps = {
            row[0]: (row[1], row[2])
            for row in ontology.run_query(
                self.graph, self.namespace, ontology.QUERIES["unclassified_copies"]
            )
        }

    # --- status ---------------------------------------------------------

    def _term_status(self, term_id, rows):
        if rows is None:
            return NO_PORTAL
        row = rows.get(term_id)
        if row is None:
            return "unknown (not in the approval portal)"
        if row["status"] == "approved":
            return "approved"
        if row["open_question"] is not None:
            return waiting(row["open_question"])
        return PROPOSED

    def _item_status(self, item_id, rows):
        """The status of a concept, relation or rule as the files word it."""
        if rows is None:
            return {"status": NO_PORTAL}
        row = rows.get(item_id)
        if row is None:
            return {"status": "unknown (not in the approval portal)"}
        if row["approved"] == self.items[item_id]["statement"]:
            return {"status": "approved"}
        if row["open_question"] is not None:
            found = {"status": waiting(row["open_question"])}
        elif row["state"] == "submitted":
            found = {"status": CHECKED}
        elif row["state"] == "rejected":
            found = {"status": REJECTED}
        else:
            found = {"status": PROPOSED}
        if row["approved"] is not None:
            found["a_different_wording_is_approved"] = row["approved"]
        return found

    def _question(self, number):
        item = self.questions[number]
        return {"number": number, "question": item["question"],
                "decided_by": item["owner"]}

    def _term(self, term_id, rows):
        term = self.terms[term_id]
        row = (rows or {}).get(term_id)
        current = row or term
        result = {
            "term": current["name"],
            "status": self._term_status(term_id, rows),
            "definition": current["definition"],
            "owner_role": current["owner"],
            "definition_from": "approval portal" if row else
                               "glossary file, which may be out of date",
            "fields": term.get("fields", []),
        }
        if term.get("cde"):
            result["critical_data_element"] = term["cde"]
        number = current.get("open_question")
        if number is not None:
            result["open_question"] = self._question(number)
        if row and row["change_pending"]:
            result["change_pending"] = "A new definition is waiting for a decision."
        return result

    # --- finding things -------------------------------------------------

    def _match_terms(self, query):
        wanted = normal(query)
        if not wanted:
            return []
        names = {
            term_id: {normal(term_id), normal(term["name"]),
                      normal(term.get("cde", term_id))}
            for term_id, term in self.terms.items()
        }
        exact = [i for i, found in names.items() if wanted in found]
        if exact:
            return exact
        partial = [
            i for i, term in self.terms.items()
            if wanted in normal(term["name"]) or normal(term["name"]) in wanted
        ]
        if partial:
            return sorted(partial, key=lambda i: -len(self.terms[i]["name"]))[:5]
        return [
            i for i, term in self.terms.items()
            if wanted in normal(term["definition"])
        ][:5]

    def _close_names(self, query):
        names = [t["name"] for t in self.terms.values()]
        return difflib.get_close_matches(query, names, n=5, cutoff=0.3)

    def _not_found(self, what, query, suggestions):
        return {"found": False,
                "message": f"No {what} matches '{query}'. Tell the user it is not in"
                           " the governance records. Do not describe it from your"
                           " own knowledge.",
                "did_you_mean": suggestions}

    # --- the five tools -------------------------------------------------

    def find_term(self, query):
        matches = self._match_terms(query)
        if not matches:
            return self._not_found("term", query, self._close_names(query))
        rows = self.portal()
        return {"found": True, "note": NOTE,
                "terms": [self._term(i, rows) for i in matches]}

    def describe_field(self, field):
        wanted = str(field).strip().lower()
        matches = [n for n in self.fields
                   if n == wanted or n.split(".")[1] == wanted.replace(" ", "_")]
        if not matches:
            return self._not_found(
                "field", field,
                difflib.get_close_matches(wanted, list(self.fields), n=5, cutoff=0.3))
        rows = self.portal()
        out = []
        for name in matches:
            item = {"field": name, "type": self.fields[name]["type"],
                    "status": PROPOSED}
            if name in self.contract:
                table, published = self.contract[name]
                item["in_data_contract"] = True
                item["classification"] = published.get("classification", "none recorded")
                item["description"] = published.get("description", "")
                item["quality_rule_ids"] = [r["id"] for r in published.get("quality", [])]
                item["table_rule_ids"] = [r["id"] for r in table.get("quality", [])]
            else:
                item["in_data_contract"] = False
                item["classification"] = "none recorded"
            if name in self.gaps:
                term, level = self.gaps[name]
                item["warning"] = (f"Not classified, although another field for"
                                   f" '{term}' is {level}.")
            item["terms"] = [
                {"term": t["name"], "status": self._term_status(i, rows)}
                for i, t in self.terms.items() if name in t.get("fields", [])
            ]
            out.append(item)
        return {"found": True, "note": NOTE, "fields": out}

    def get_concept(self, name):
        wanted = normal(name).replace(" ", "")
        match = next(
            (c for c in self.concepts.values()
             if wanted in (normal(c["id"]).replace(" ", ""),
                           normal(c["label"]).replace(" ", ""))), None)
        if match is None:
            return self._not_found(
                "concept", name, [c["label"] for c in self.concepts.values()])
        label = {i: c["label"] for i, c in self.concepts.items()}
        key = match["id"]
        item_rows = self.item_rows()
        result = {
            "concept": match["label"],
            **self._item_status(f"concept:{key}", item_rows),
            "is_a_kind_of": label.get(match.get("parent")),
            "kinds_of_it": [c["label"] for c in self.concepts.values()
                            if c.get("parent") == key],
            "relations": [],
            "rules": [
                {"rule": r["meaning"],
                 **self._item_status(f"constraint:{key}.{r['property']}", item_rows)}
                for r in self.data["concepts"]["rules"] if r["concept"] == key],
        }
        for item in self.data["concepts"]["properties"]:
            if key in (item["domain"], item["range"]):
                relation = {"relation": f"{label[item['domain']]} {item['label']}"
                                        f" {label[item['range']]}",
                            **self._item_status(f"relation:{item['id']}", item_rows)}
                if item.get("open_question"):
                    relation["not_settled"] = self._question(item["open_question"])
                result["relations"].append(relation)
        if match.get("exposure"):
            result["counts_towards_exposure"] = match["exposure"]
            result["why"] = match["basis"]
        if match.get("open_question") and result["status"] != "approved":
            result["open_question"] = self._question(match["open_question"])
        if match.get("term"):
            rows = self.portal()
            term = self._term(match["term"], rows)
            result["glossary_term"] = {"term": term["term"], "status": term["status"]}
        return {"found": True, "note": NOTE, "concept": result}

    def what_is_affected(self, term):
        matches = self._match_terms(term)
        if not matches:
            return self._not_found("term", term, self._close_names(term))
        rows = self.portal()
        term_id = matches[0]
        affected = {}
        for kind, item in ontology.run_query(
                self.graph, self.namespace, ontology.impact_query(term_id)):
            affected.setdefault(kind, []).append(item)
        return {
            "found": True, "note": NOTE,
            "term": self.terms[term_id]["name"],
            "status": self._term_status(term_id, rows),
            "affected": affected,
            "links_status": PROPOSED,
            "limit": "These follow links between terms, fields and open questions."
                     " They are not data lineage, so check before relying on them.",
        }

    def _rule(self, rule, rows, full):
        item = self.items[f"rule:{rule['id']}"]
        row = (rows or {}).get(item["id"])
        # The portal is the record: show its wording, which a steward may have
        # corrected, and call it approved only if that wording is approved.
        wording = (row["approved"] or row["statement"]) if row else item["statement"]
        if row and row["approved"] is not None:
            status = {"status": "approved"}
            if item["statement"] != row["approved"]:
                status["note"] = "The rules file words this differently."
        else:
            status = self._item_status(item["id"], rows)
        found = {"id": rule["id"], **status}
        if not full:
            found["rule"] = wording.split("\n")[0]
            return found
        found.update(
            wording=wording,
            owner_role=row["owner"] if row else item["owner"],
            source=dict(item["evidence"])["Source"],
            fields=rule["fields"],
            today=f"{rule['today']['state']}: {rule['today']['detail']}",
            to_settle=rule["unclear"],
        )
        checks = self.check_rows()
        if rule["check"] != "automatic":
            found["last_check"] = "none: a person has to judge this rule"
        elif checks is None:
            found["last_check"] = NO_PORTAL
        elif rule["id"] not in checks:
            found["last_check"] = "no check has been run"
        else:
            found["last_check"] = self._check(checks[rule["id"]])
        return found

    def get_quality_rules(self, about=""):
        wanted = str(about).strip().lower().strip("`")
        rules = self.register["rules"]
        rows = self.item_rows()
        if wanted in ("", "all"):
            return {"found": True, "note": NOTE,
                    "rules": [self._rule(r, rows, full=False) for r in rules]}
        number = wanted.replace("b239", "").strip(" -")
        matches = [r for r in rules
                   if wanted == r["id"].lower() or number == r["id"].split("-")[1]]
        if not matches:
            matches = [r for r in rules
                       if any(wanted in (f.lower(), f.lower().split(".")[-1])
                              or f.lower().split(".")[-1] == wanted.replace(" ", "_")
                              for f in r["fields"])]
        if not matches:
            matches = [r for r in rules if normal(wanted) in normal(r["rule"])]
        if not matches:
            return self._not_found("quality rule", about, [])
        return {"found": True, "note": NOTE,
                "rules": [self._rule(r, rows, full=len(matches) <= 5)
                          for r in matches]}

    def _check(self, result):
        return {
            "outcome": result["outcome"].upper(),
            "basis": COUNTS if result["counts"] else TRIAL,
            "run_at": result["run_at"].strftime("%Y-%m-%d %H:%M UTC"),
            "found_by_the_check": result["detail"],
            "does_not_test": result["not_tested"],
        }

    def get_check_results(self, about=""):
        """Stored results only. Nothing is run or judged here."""
        results = self.check_rows()
        if results is None:
            return {"found": False, "message": f"Check results are {NO_PORTAL}."}
        if not results:
            return {"found": False,
                    "message": "No check has been run, so nothing has passed or"
                               " failed."}
        wanted = str(about).strip().lower()
        chosen = sorted(results)
        if "fail" in wanted:
            chosen = [i for i in chosen if results[i]["outcome"] == "fail"]
        elif "pass" in wanted:
            chosen = [i for i in chosen if results[i]["outcome"] == "pass"]
        elif wanted not in ("", "all"):
            chosen = [i for i in chosen if i.lower().endswith(wanted.split("-")[-1])]
        rows = self.item_rows()
        counted = sum(r["counts"] for r in results.values())
        tally = {o: sum(r["outcome"] == o for r in results.values())
                 for o in ("pass", "fail", "not run")}
        out = []
        for rule_id in chosen:
            item = self.items.get(f"rule:{rule_id}")
            row = (rows or {}).get(f"rule:{rule_id}")
            entry = {"id": rule_id, **self._check(results[rule_id])}
            if item:
                entry["rule"] = item["title"].split(": ", 1)[1]
                entry["owner_role"] = row["owner"] if row else item["owner"]
                entry["status"] = ("approved" if row and row["approved"] is not None
                                   else self._item_status(item["id"], rows)["status"])
            out.append(entry)
        return {
            "found": True,
            "note": "Give each outcome with its basis. Do not call a trial result"
                    " an official pass or failure.",
            "summary": f"{len(results)} checks have results: {tally['pass']} pass,"
                       f" {tally['fail']} fail, {tally['not run']} not run."
                       f" {counted} of them count.",
            "results": out,
        }

    def _gap_report(self):
        found = self.source_rows()
        if found is None:
            return None
        rows = self.portal() or {}
        elements = [
            {"id": term["cde"], "name": (rows.get(term_id) or term)["name"],
             "owner": (rows.get(term_id) or term)["owner"]}
            for term_id, term in self.terms.items()
            if term.get("cde", "").startswith("CDE-")
        ]
        return gap_report.build(elements, *found)

    def _match_elements(self, query, report):
        wanted = normal(query)
        ids = {term["cde"]: term_id for term_id, term in self.terms.items()
               if term.get("cde")}
        names = {e["id"]: {normal(e["id"]), normal(e["name"]),
                           normal(ids[e["id"]])} for e in report["elements"]}
        exact = [e for e in report["elements"] if wanted in names[e["id"]]]
        return exact or [e for e in report["elements"]
                         if wanted and wanted in normal(e["name"])]

    def get_element_sources(self, element=""):
        """Which systems hold an element. Only approved mappings count."""
        report = self._gap_report()
        if report is None:
            return {"found": False, "message": f"Source mappings are {NO_PORTAL}."}

        def holds(holdings, status):
            return [{"system": h["system"], "column": h["column"], "status": status,
                     "blank": f"{h['blank']} of {h['rows']} rows"} for h in holdings]

        progress = (f"{report['reviewed']} of {report['columns']} scanned columns"
                    " have an approved mapping.")
        note = ("Only approved sources are sources. Name the others as drafts that"
                " are not approved.")
        if normal(element) in ("", "all"):
            entries = report["elements"]
            return {
                "found": True, "status": progress, "note": note,
                "with_approved_sources": [
                    f"{e['id']} {e['name']}: {e['systems']} system(s)"
                    for e in entries if e["systems"]],
                "with_drafts_only": [
                    f"{e['id']} {e['name']}" for e in entries
                    if e["waiting"] and not e["systems"]],
                "with_nothing_found": [
                    f"{e['id']} {e['name']}" for e in entries
                    if not e["waiting"] and not e["systems"]],
            }
        matches = self._match_elements(element, report)
        if not matches:
            return self._not_found(
                "critical data element", element,
                difflib.get_close_matches(
                    str(element), [e["name"] for e in report["elements"]], n=5,
                    cutoff=0.3))
        return {
            "found": True, "note": note,
            "elements": [{
                "element": f"{e['id']} {e['name']}", "owner_role": e["owner"],
                "status": e["finding"],
                "approved_sources": holds(e["approved"], "approved"),
                "drafts_not_approved": holds(e["waiting"], "proposed (not approved)"),
            } for e in matches[:5]],
            "progress": progress,
        }

    # --- lineage --------------------------------------------------------

    def _lineage(self, flows, sources, rows):
        """The same view as the portal's Lineage page."""
        mappings, scan = sources
        terms = [
            {**term, **{k: rows[i][k] for k in ("name", "definition", "owner", "status")}}
            if i in rows else term for i, term in self.terms.items()]
        return lineage.build(
            *lineage.read(REGISTER, CONTRACT), scan,
            {(m["source_id"], m["column"]): m for m in mappings}, terms,
            list(flows.values()))

    def get_lineage(self, about=""):
        """Where data comes from and goes, with each flow's approval."""
        flows, sources, rows = self.flow_rows(), self.source_rows(), self.portal()
        if flows is None or sources is None or rows is None:
            return {"found": False, "message": f"Lineage is {NO_PORTAL}."}
        view = self._lineage(flows, sources, rows)
        note = ("A flow and a business term are approved separately, by different"
                " people. Never give one as the reason for the other. No flow has"
                " been confirmed from the data. " + NOTE)

        def used(line):
            return line["use"] + (f": {line['rule']}" if line.get("rule") else "")

        def field(entry):
            return {
                "field": entry["field"],
                "business_term": [
                    {"name": t["name"], "term_status": self._term_status(t["id"], rows)}
                    for t in entry["terms"]],
                "comes_from": [
                    {"system": s["system"], "column": s["column"], "used": used(s),
                     "status": FLOW_STATUS[s["state"]]}
                    for s in entry["sources"]] or "no feed is declared",
            }

        def flow(found):
            result = {"from": found["from_name"], "to": found["to_name"],
                      "how": f"{found['how']}, {found['frequency']}",
                      "status": FLOW_STATUS[found["state"]]}
            if found["pending"]:
                result["change"] = "A change is waiting and is not approved."
            return result

        # a model may write "lending.column.exposure_amount"
        wanted = normal(re.sub(r"(?i)\b(column|field)\b", " ", str(about)))
        wanted = re.sub(r"[ .]*\.[ .]*", ".", wanted)
        if wanted in ("", "all"):
            unfed = {}
            for entry in view["fields"]:
                if not entry["sources"]:
                    unfed[entry["table"]] = unfed.get(entry["table"], 0) + 1
            return {"found": True, "note": note,
                    "flows": [flow(f) for f in view["flows"]],
                    "published_fields_with_no_feed": unfed}

        def names(system_id, name):
            # "lending", "Lending system" and "Lending" all mean the same system
            return {normal(system_id), normal(name), normal(name).rsplit(" ", 1)[0]}

        in_terms = {f for i, t in self.terms.items()
                    if wanted in (normal(i), normal(t["name"]),
                                  normal((rows.get(i) or t)["name"]))
                    for f in t.get("fields", [])}
        fields = [e for e in view["fields"]
                  if e["field"] in in_terms
                  or wanted in (normal(e["field"]), normal(e["field"].split(".")[1]))]
        goes_to = [
            {"system": f["from_name"], "column": c["column"], "into": c["into"],
             "used": used(c), "status": FLOW_STATUS[f["state"]]}
            for f in view["flows"] for c in f["columns"]
            if wanted in (normal(c["column"]), normal(f"{f['from']}.{c['column']}"),
                          normal(f"{f['from']} {c['column']}"))]
        of_system = [
            {**flow(f), "carries": [f"{c['column']} into {c['into']} ({used(c)})"
                                    for c in f["columns"]]}
            for f in view["flows"]
            if not fields and (wanted in names(f["from"], f["from_name"])
                               or wanted in names(f["to"], f["to_name"]))]
        others = [e for e in view["fields"]
                  if e not in fields and wanted in normal(e["field"].split(".")[1])]
        if not (fields or goes_to or of_system):
            fields, others = others, []
        if not (fields or goes_to or of_system):
            return self._not_found(
                "field, term, system or column", about,
                difflib.get_close_matches(
                    str(about), [e["field"] for e in view["fields"]], n=5, cutoff=0.4))
        result = {"found": True, "note": note}
        if fields:
            result["published_fields"] = [field(e) for e in fields[:8]]
        if goes_to:
            result["source_column_goes_to"] = goes_to
        if of_system:
            result["flows"] = of_system
        if others:
            result["other_fields_with_this_word"] = [e["field"] for e in others]
        return result

    def list_open_questions(self):
        rows = self.portal()
        out = []
        for number in self.questions:
            said = [i for i, t in self.terms.items() if t.get("open_question") == number]
            if rows is None:
                still, answered = said, []
            else:
                still = [i for i, r in rows.items() if r["open_question"] == number]
                answered = [i for i in said
                            if i in rows and rows[i]["open_question"] is None]
            item = self._question(number)
            item["status"] = NO_PORTAL if rows is None else "open"
            item["terms_waiting"] = [self.terms[i]["name"] for i in still
                                     if i in self.terms]
            if answered:
                item["answered_for_terms"] = [self.terms[i]["name"] for i in answered]
            out.append(item)
        return {"found": True, "open_questions": out}


def watched_files():
    """The files a Governance reads when it starts."""
    return [*ontology.INPUTS.values(), review_items.OWNERS, review_items.RULES,
            review_items.STANDARDS]


class Fresh:
    """A Governance that rebuilds itself when one of its input files changes.

    Without this the assistant keeps answering from the files it read at start.
    If the changed files do not build (a broken reference, a half-saved edit) the
    last good version keeps answering and `problem` says why.
    """

    def __init__(self, make, files=watched_files):
        self._make, self._files = make, files
        self._stamp = self._look()
        self._current = make()
        self.problem = None

    def _look(self):
        return tuple((str(p), p.stat().st_mtime_ns if p.exists() else None)
                     for p in self._files())

    def __getattr__(self, name):
        if name.startswith("_") or name == "problem":
            raise AttributeError(name)
        stamp = self._look()
        if stamp != self._stamp:
            self._stamp = stamp
            try:
                self._current = self._make()
                self.problem = None
            except Exception as error:  # keep serving the last good version
                self.problem = f"{type(error).__name__}: {error}"
        return getattr(self._current, name)
