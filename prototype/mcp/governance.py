"""Answer questions from the governance artefacts. Read only, metadata only.

Sources: glossary, information model, data contract and ontology (YAML files),
and the approval portal for the current status of glossary terms. Only a term
the portal shows as approved is ever called approved.
"""

import difflib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ontology"))

import build_ontology as ontology

PROPOSED = "proposed (not approved by any owner)"
NO_PORTAL = "unknown (the approval portal cannot be reached)"
NOTE = "Repeat each item's status, in these words, in your answer."


def waiting(number):
    return f"not approved: waiting on open question {number}"


def normal(text):
    return " ".join(str(text).lower().replace("-", " ").replace("_", " ").split())


class Governance:
    def __init__(self, portal, data=None):
        """portal() returns {term id: row}, or None if it cannot be reached."""
        self.portal = portal
        self.data = data or ontology.load_inputs()
        errors = ontology.input_errors(self.data)
        if errors:
            raise ValueError("Broken references: " + "; ".join(errors))
        parts = ontology.build_graphs(self.data)
        self.graph = parts[0] + parts[1] + parts[2]
        self.namespace = self.data["concepts"]["namespace"]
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
        result = {
            "concept": match["label"],
            "status": waiting(match["open_question"])
                      if match.get("open_question") else PROPOSED,
            "is_a_kind_of": label.get(match.get("parent")),
            "kinds_of_it": [c["label"] for c in self.concepts.values()
                            if c.get("parent") == key],
            "relations": [],
            "proposed_rules": [r["meaning"] for r in self.data["concepts"]["rules"]
                               if r["concept"] == key],
        }
        for item in self.data["concepts"]["properties"]:
            if key in (item["domain"], item["range"]):
                relation = {"relation": f"{label[item['domain']]} {item['label']}"
                                        f" {label[item['range']]}"}
                if item.get("open_question"):
                    relation["not_settled"] = self._question(item["open_question"])
                result["relations"].append(relation)
        if match.get("exposure"):
            result["counts_towards_exposure"] = match["exposure"]
            result["why"] = match["basis"]
        if match.get("open_question"):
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
