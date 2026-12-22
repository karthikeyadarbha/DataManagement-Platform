"""Build the governance metadata ontology and its graph of what the platform holds.

The first ontology (build_ontology.py) describes the business: clients, holdings,
exposure. This one describes the metadata about it in four areas: governance
(products, fields, owner roles, tags, rules and their clauses), business metadata
(terms, critical data elements, domains), lineage (systems, flows, column mappings)
and data quality (dimensions, checks, incidents, exceptions). The graph is filled
from the contract, glossary, owners file, source register and the two rule
registers, so a question about metadata, lineage or quality is a query, not a search.

  python build_governance.py          # write the files
  python build_governance.py --check  # fail if a generated file is out of date

The OWL restrictions are statements. Nothing here runs a reasoner. The checks on
the graph are the queries on the page.
"""

import argparse
import html
import re
import sys
from pathlib import Path

import yaml
from rdflib import BNode, Graph, Literal, Namespace
from rdflib.namespace import OWL, RDF, RDFS, XSD

import build_ontology as bo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "model"))
from quality_coverage import (DIMENSION_ALIASES, SCOPE_KEYS, field_facts,  # noqa: E402
                              resolve_scope)

HERE = Path(__file__).resolve().parent
OUT = HERE / "generated"
MODEL = HERE.parent / "model"
RULES = HERE.parent / "rules"
INPUTS = {
    "concepts": HERE / "governance.concepts.yaml",
    "contract": HERE.parent / "contract" / "customer.odcs.yaml",
    "glossary": MODEL / "customer.glossary.yaml",
    "owners": MODEL / "customer.owners.yaml",
    "sources": HERE.parent / "assessment" / "sources.yaml",
    "customer": HERE / "customer.concepts.yaml",
    "bcbs": RULES / "bcbs239.rules.yaml",
    "standards": RULES / "standards.rules.yaml",
}


def load_inputs():
    data = {n: yaml.safe_load(p.read_text(encoding="utf-8")) for n, p in INPUTS.items()}
    data["program_checks"] = program_checks()
    return data


def program_checks():
    """The IDs of the rules that ../checks/checks.py can run, read without running it."""
    text = (HERE.parent / "checks" / "checks.py").read_text(encoding="utf-8")
    return sorted(set(re.findall(r'^    "(B239-\d+)": \(', text, re.M)))


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def all_rules(data):
    """[(rule, clause id, [clause ids], document id, document title)] from both registers."""
    found = []
    source = data["bcbs"]["source"]
    for rule in data["bcbs"]["rules"]:
        places = [rule["where"]] + ([{k: v for k, v in rule["also"].items()
                                      if k != "quote"}] if "also" in rule else [])
        clauses = [f"BCBS239/{k}-{v}" for p in places for k, v in p.items()]
        found.append((rule, clauses, "BCBS239", source["title"]))
    sources = data["standards"]["sources"]
    for rule in data["standards"]["rules"]:
        places = [rule["where"]] + ([rule["also"]] if "also" in rule else [])
        clauses = [f"{p['doc']}/section-{p['section']}" for p in places]
        found.append((rule, clauses, rule["where"]["doc"],
                      sources[rule["where"]["doc"]]["title"]))
    return found


def owner_role(name):
    return name.split(" (")[0].strip()


def input_errors(data):
    concepts, contract = data["concepts"], data["contract"]
    ids = {c["id"] for c in concepts["concepts"]}
    props = {p["id"] for p in concepts["properties"]}
    areas = {a["id"] for a in concepts["areas"]}
    rule_ids = {r["id"] for r, *_ in all_rules(data)}
    published = {f"{t['name']}.{f['name']}" for t in contract["schema"]
                 for f in t["properties"]}
    errors = []
    for c in concepts["concepts"]:
        errors += [f"{c['id']}: unknown area {a}" for a in c["positions"] if a not in areas]
    for item in concepts["properties"]:
        for end in ("domain", "range"):
            if item[end] not in ids:
                errors.append(f"{item['id']}: unknown {end} {item[end]}")
        for area in item.get("area", ["ownership"]):
            shown = {c["id"] for c in concepts["concepts"] if area in c["positions"]}
            if area not in areas:
                errors.append(f"{item['id']}: unknown area {area}")
            elif not {item["domain"], item["range"]} <= shown:
                errors.append(f"{item['id']}: both ends must be drawn in {area}")
    for rule in concepts["rules"]:
        if rule["concept"] not in ids or rule["property"] not in props:
            errors.append(f"restriction on {rule['concept']}: unknown concept or property")
        if rule["kind"] not in bo.CARDINALITY:
            errors.append(f"restriction on {rule['concept']}: unknown kind {rule['kind']}")
        errors += [f"restriction on {rule['concept']}: unknown rule {r}"
                   for r in rule["from"] if r not in rule_ids]
    for table in contract["schema"]:
        for field in table["properties"]:
            if field["classification"] not in concepts["tags"]:
                errors.append(f"{table['name']}.{field['name']}: tag "
                              f"{field['classification']} is not one of the five")
    owned = {k.split(":", 1)[1] for k in data["owners"]["owners"] if k.startswith("rule:")}
    errors += [f"rule {r}: no owner in the owners file" for r in sorted(rule_ids - owned)]
    known = {s["id"] for s in data["sources"]["sources"] + data["sources"]["other_systems"]}
    for feed in data["sources"]["feeds"]:
        for end in ("from", "to"):
            if feed[end] not in known:
                errors.append(f"flow {feed['from']} to {feed['to']}: unknown system {feed[end]}")
        errors += [f"flow {feed['from']} to {feed['to']}: {c['into']} is not a published field"
                   for c in feed["columns"] if c["into"] not in published]
    errors += [f"coverage '{row['element']}': unknown rule {r}"
               for row in concepts["coverage"] for r in row["rules"] if r not in rule_ids]
    six = [d.lower() for d in concepts["dimensions"]]
    facts = field_facts(contract)
    for rule, *_ in all_rules(data):
        spec = rule.get("quality")
        if not spec:
            continue
        if spec["dimension"] not in six:
            errors.append(f"rule {rule['id']}: {spec['dimension']} is not one of the six dimensions")
        extra = set(spec["scope"]) - SCOPE_KEYS
        if extra:
            errors.append(f"rule {rule['id']}: unknown scope key {sorted(extra)}")
        for name in spec["scope"].get("fields", []):
            if name not in facts:
                errors.append(f"rule {rule['id']}: {name} is not a published attribute")
        if not spec["scope"].get("product") and not resolve_scope(spec["scope"], facts):
            errors.append(f"rule {rule['id']}: its scope reaches no attribute")
    domains = {d["id"] for d in data["customer"]["domains"]}
    errors += [f"domain_lines: unknown domain {d}" for d in concepts["domain_lines"]
               if d not in domains]
    errors += [f"domain {d}: serves no business line" for d in sorted(domains)
               if d not in concepts["domain_lines"]]
    errors += [f"domain_lines {d}: unknown business line {b}"
               for d, lines in concepts["domain_lines"].items() for b in lines
               if b not in concepts["business_lines"]]
    return errors


KINDS = {"product": "DataProduct", "field": "Field", "term": "BusinessTerm",
         "tag": "ClassificationTag", "role": "OwnerRole", "rule": "QualityRule",
         "clause": "Clause", "document": "SourceDocument", "cde": "CriticalDataElement",
         "domain": "DataDomain", "line": "BusinessLine", "system": "System",
         "flow": "DataFlow", "mapping": "ColumnMapping", "column": "SourceColumn", "dimension": "QualityDimension",
         "check": "QualityCheck", "table": "Table", "contract": "DataContract",
         "sla": "ServiceLevel", "expectation": "QualityExpectation"}


def build_graphs(data, area=None):
    """Return (ontology graph, instance graph) for one area, or for all of them."""
    concepts, contract = data["concepts"], data["contract"]
    G = Namespace(concepts["namespace"])

    def graph():
        g = Graph()
        g.bind("g", G)
        g.bind("owl", OWL)
        return g

    ontology, facts = graph(), graph()
    text = lambda v: Literal(v, lang="en")

    kept = {c["id"] for c in concepts["concepts"] if area is None or area in c["positions"]}
    kept_props = {p["id"] for p in concepts["properties"]
                  if area is None or area in p.get("area", ["ownership"])}
    for c in concepts["concepts"]:
        if c["id"] not in kept:
            continue
        ontology.add((G[c["id"]], RDF.type, OWL.Class))
        ontology.add((G[c["id"]], RDFS.label, text(c["label"])))
        ontology.add((G[c["id"]], RDFS.comment, text(c["meaning"])))
        ontology.add((G[c["id"]], G.damaKnowledgeArea, Literal(c["dama"])))
    ranges = {p["id"]: G[p["range"]] for p in concepts["properties"]}
    for p in concepts["properties"]:
        if p["id"] not in kept_props:
            continue
        ontology.add((G[p["id"]], RDF.type, OWL.ObjectProperty))
        ontology.add((G[p["id"]], RDFS.label, text(p["label"])))
        ontology.add((G[p["id"]], RDFS.domain, G[p["domain"]]))
        ontology.add((G[p["id"]], RDFS.range, G[p["range"]]))
    for number, rule in enumerate(concepts["rules"]):
        if rule["concept"] not in kept or rule["property"] not in kept_props:
            continue
        node = BNode(f"restriction{number:02d}")
        ontology.add((G[rule["concept"]], RDFS.subClassOf, node))
        ontology.add((node, RDF.type, OWL.Restriction))
        ontology.add((node, OWL.onProperty, G[rule["property"]]))
        ontology.add((node, OWL.onClass, ranges[rule["property"]]))
        ontology.add((node, bo.CARDINALITY[rule["kind"]],
                      Literal(rule["count"], datatype=XSD.nonNegativeInteger)))
        ontology.add((node, RDFS.comment, text(rule["meaning"])))
        for rule_id in rule["from"]:
            ontology.add((node, G.draftedFromRule, Literal(rule_id)))

    def individual(kind, key, label):
        uri = G[f"{kind}/{key}"]
        facts.add((uri, RDF.type, G[KINDS[kind]]))
        facts.add((uri, RDFS.label, Literal(label)))
        return uri

    role = lambda name: individual("role", slug(owner_role(name)), owner_role(name))
    for tag in concepts["tags"]:
        individual("tag", tag, tag)

    # business lines, domains and the terms in them
    for line in concepts["business_lines"]:
        individual("line", slug(line), line)
    domains = {}
    for d in data["customer"]["domains"]:
        uri = domains[d["id"]] = individual("domain", d["id"], d["label"])
        facts.add((uri, G.bianAnchor, Literal(d["bian"])))
        facts.add((uri, G.bianFit, Literal(d["fit"])))
        for line in concepts["domain_lines"][d["id"]]:
            facts.add((uri, G.domainServes, G[f"line/{slug(line)}"]))

    # the product, its fields, tags and critical data elements
    product = individual("product", contract["id"], contract["name"])
    for member in contract["team"]["members"]:
        if member["role"] == "owner":
            facts.add((product, G.productOwnedBy, role(member["name"])))
    agreement = individual("contract", contract["id"],
                           f"{contract['name']} contract, version {contract['version']}")
    for key in ("apiVersion", "version", "status"):
        facts.add((agreement, G[key], Literal(str(contract[key]))))
    facts.add((product, G.describedBy, agreement))
    for sla in contract.get("slaProperties", []):
        level = individual("sla", sla["id"], f"{sla['id']}: {sla['property']} {sla['value']}")
        facts.add((level, G.slaProperty, Literal(sla["property"])))
        facts.add((level, G.slaValue, Literal(str(sla["value"]))))
        facts.add((product, G.promises, level))
    field_uris, contract_checks = {}, []
    for table in contract["schema"]:
        table_uri = individual("table", table["name"], table["name"])
        facts.add((table_uri, G.physicalType, Literal(table["physicalType"])))
        facts.add((product, G.hasTable, table_uri))
        contract_checks += [(c, table["name"], None) for c in table.get("quality", [])]
        for field in table["properties"]:
            name = f"{table['name']}.{field['name']}"
            uri = field_uris[name] = individual("field", name, name)
            facts.add((uri, G.inTable, table_uri))
            for key in ("logicalType", "physicalType"):
                facts.add((uri, G[key], Literal(field[key])))
            for key in ("required", "primaryKey"):
                facts.add((uri, G[key], Literal(bool(field.get(key, False)))))
            if field.get("description"):
                facts.add((uri, G.description, Literal(field["description"])))
            facts.add((product, G.hasField, uri))
            facts.add((uri, G.classifiedAs, G[f"tag/{field['classification']}"]))
            contract_checks += [(c, table["name"], uri) for c in field.get("quality", [])]
            for custom in field.get("customProperties", []):
                if custom["property"] == "cdeId":
                    cde = individual("cde", custom["value"], custom["value"])
                    facts.add((uri, G.identifiedAs, cde))
    for term in data["glossary"]["terms"]:
        uri = individual("term", term["id"], term["name"])
        facts.add((uri, G.termOwnedBy, role(term["owner"])))
        facts.add((uri, G.status, Literal(term["status"])))
        facts.add((uri, G.termInDomain,
                   domains[bo.domain_of(term, data["customer"])]))
        for name in term.get("fields", []):
            if name in field_uris:
                facts.add((field_uris[name], G.boundTo, uri))

    # lineage: systems, flows and the columns that feed published fields
    for entry in data["sources"]["sources"] + data["sources"]["other_systems"]:
        uri = individual("system", entry["id"], entry["name"])
        facts.add((uri, G.systemType, Literal(entry["type"])))
        facts.add((uri, G.systemOwnedBy, role(entry["owner"])))
        if entry.get("publishes") == "contract":
            facts.add((uri, G.publishes, product))
    for feed in data["sources"]["feeds"]:
        flow = individual("flow", f"{feed['from']}-{feed['to']}",
                          f"{feed['from']} to {feed['to']}")
        facts.add((flow, G.flowFrom, G[f"system/{feed['from']}"]))
        facts.add((flow, G.flowTo, G[f"system/{feed['to']}"]))
        facts.add((flow, G.evidence, Literal(feed["evidence"])))
        facts.add((flow, G.frequency, Literal(feed["frequency"])))
        for number, column in enumerate(feed["columns"], 1):
            mapping = individual(
                "mapping", f"{feed['from']}-{feed['to']}-{number:02d}",
                f"{feed['from']}.{column['column']} into {column['into']}")
            facts.add((mapping, G.inFlow, flow))
            source = individual("column", f"{feed['from']}.{column['column']}",
                                f"{feed['from']}.{column['column']}")
            facts.add((source, G.columnOf, G[f"system/{feed['from']}"]))
            facts.add((mapping, G.fromColumn, source))
            facts.add((mapping, G.use, Literal(column["use"])))
            if column.get("rule"):
                facts.add((mapping, G.calculation, Literal(column["rule"])))
            facts.add((field_uris[column["into"]], G.fedBy, mapping))

    # quality: the six dimensions, the contract's checks and the program's checks
    sop = [d.lower() for d in concepts["dimensions"]]
    for name in concepts["dimensions"]:
        facts.add((individual("dimension", name.lower(), name), G.inProcedure,
                   Literal(True)))
    for rule, table, field in contract_checks:
        check = individual("check", rule["id"], rule["id"])
        facts.add((check, G.kind, Literal("contract")))
        wanted = rule["dimension"]
        if wanted not in sop:
            facts.add((individual("dimension", wanted, wanted.capitalize()),
                       G.inProcedure, Literal(False)))
        facts.add((check, G.measures, G[f"dimension/{wanted}"]))
        if field is not None:
            facts.add((check, G.checksField, field))
        else:
            facts.add((check, G.onTable, Literal(table)))
    for rule_id in data["program_checks"]:
        check = individual("check", rule_id, f"{rule_id} (program)")
        facts.add((check, G.kind, Literal("program")))

    # rules, with the checks that implement them
    owners = data["owners"]["owners"]
    for rule, clauses, doc_id, doc_title in all_rules(data):
        uri = individual("rule", rule["id"], f"{rule['id']}: {rule['rule']}")
        facts.add((uri, G.check, Literal(rule["check"])))
        facts.add((uri, G.today, Literal(rule["today"]["state"])))
        facts.add((uri, G.ruleOwnedBy, role(owners[f"rule:{rule['id']}"]["owner"])))
        document = individual("document", doc_id, doc_title)
        for clause in clauses:
            c = individual("clause", clause, clause)
            facts.add((uri, G.citesClause, c))
            facts.add((c, G.inDocument, document))
        for name in rule.get("fields", []):
            if name in field_uris:
                facts.add((uri, G.appliesTo, field_uris[name]))
        for check_id in rule.get("existing_rules", []):
            facts.add((uri, G.implementedBy, G[f"check/{check_id}"]))
        if rule["id"] in data["program_checks"]:
            facts.add((uri, G.implementedBy, G[f"check/{rule['id']}"]))
    # quality expectations: what each rule asks of each attribute, and what tests it
    info = field_facts(contract)
    alias = {k: v for k, v in concepts.get("dimension_aliases", {}).items()}
    attribute_checks, table_checks = {}, {}
    for check, table_name, field_uri in contract_checks:
        dim = alias.get(check["dimension"], check["dimension"])
        if field_uri is None:
            table_checks.setdefault((table_name, dim), []).append(check["id"])
        else:
            name = str(field_uri).split("field/", 1)[1]
            attribute_checks.setdefault((name, dim), []).append(check["id"])
    for rule, clauses, doc_id, doc_title in all_rules(data):
        spec = rule.get("quality")
        if not spec or spec["scope"].get("product"):
            continue
        dim = spec["dimension"]
        for name in resolve_scope(spec["scope"], info):
            exp = individual("expectation", f"{rule['id']}.{name}.{dim}",
                             f"{rule['id']}: {name}, {dim}")
            facts.add((exp, G.expectsOn, field_uris[name]))
            facts.add((exp, G.forDimension, G[f"dimension/{dim}"]))
            facts.add((exp, G.statedBy, G[f"rule/{rule['id']}"]))
            if spec.get("severity"):
                facts.add((exp, G.severity, Literal(spec["severity"])))
            for check_id in attribute_checks.get((name, dim), []):
                facts.add((exp, G.testedBy, G[f"check/{check_id}"]))
            for check_id in table_checks.get((info[name]["table"], dim), []):
                facts.add((exp, G.tableCheck, Literal(check_id)))
            if rule["id"] in data["program_checks"]:
                facts.add((exp, G.testedBy, G[f"check/{rule['id']}"]))
    if area is not None:
        facts = area_facts(facts, G, kept, kept_props)
    return ontology, facts


def area_facts(facts, G, kept, kept_props):
    """The part of the instance graph that belongs to one area's concepts."""
    prefix = str(G)
    local = lambda uri: str(uri)[len(prefix):] if str(uri).startswith(prefix) else None
    types = {}
    for subject, _, kind in facts.triples((None, RDF.type, None)):
        types.setdefault(subject, set()).add(local(kind))
    mine = lambda node: bool(types.get(node, set()) & kept)
    part = Graph()
    part.bind("g", G)
    part.bind("owl", OWL)
    for subject, predicate, obj in facts:
        if predicate == RDF.type:
            keep = local(obj) in kept
        elif not mine(subject):
            keep = False
        elif isinstance(obj, Literal):
            keep = True
        else:
            keep = local(predicate) in kept_props and mine(obj)
        if keep:
            part.add((subject, predicate, obj))
    return part


PREFIX = """PREFIX g: <{namespace}>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
"""

QUERIES = {
    # governance
    "no_term": """
        SELECT ?field WHERE {
          ?f a g:Field ; rdfs:label ?field .
          FILTER NOT EXISTS { ?f g:boundTo ?t }
        } ORDER BY ?field""",
    "sensitive_no_term": """
        SELECT ?field ?tag WHERE {
          ?f a g:Field ; rdfs:label ?field ; g:classifiedAs ?t . ?t rdfs:label ?tag .
          FILTER NOT EXISTS { ?f g:boundTo ?x }
          FILTER(?tag NOT IN ("INTERNAL", "PUBLIC"))
        } ORDER BY ?tag ?field""",
    "by_tag": """
        SELECT ?tag (COUNT(?f) AS ?fields) WHERE {
          ?t a g:ClassificationTag ; rdfs:label ?tag .
          OPTIONAL { ?f g:classifiedAs ?t }
        } GROUP BY ?tag ORDER BY DESC(?fields) ?tag""",
    "terms": """
        SELECT ?owner ?status (COUNT(?t) AS ?terms) WHERE {
          ?t a g:BusinessTerm ; g:status ?status ; g:termOwnedBy ?r . ?r rdfs:label ?owner .
        } GROUP BY ?owner ?status ORDER BY DESC(?terms) ?owner ?status""",
    "documents": """
        SELECT ?document ?state (COUNT(DISTINCT ?rule) AS ?rules) WHERE {
          ?rule a g:QualityRule ; g:today ?state ; g:citesClause ?c .
          ?c g:inDocument ?d . ?d rdfs:label ?document .
        } GROUP BY ?document ?state ORDER BY ?document ?state""",
    "rule_owners": """
        SELECT ?owner (COUNT(?rule) AS ?rules) WHERE {
          ?rule g:ruleOwnedBy ?r . ?r rdfs:label ?owner .
        } GROUP BY ?owner ORDER BY DESC(?rules) ?owner""",
    # business metadata
    "cde_no_term": """
        SELECT ?cde ?field WHERE {
          ?f g:identifiedAs ?c ; rdfs:label ?field . ?c rdfs:label ?cde .
          FILTER NOT EXISTS { ?f g:boundTo ?t }
        } ORDER BY ?cde""",
    "domains": """
        SELECT ?domain ?bian ?fit (COUNT(DISTINCT ?t) AS ?terms)
               (GROUP_CONCAT(DISTINCT ?lineLabel; separator=", ") AS ?lines) WHERE {
          ?d a g:DataDomain ; rdfs:label ?domain ; g:bianAnchor ?bian ; g:bianFit ?fit ;
             g:domainServes ?l . ?l rdfs:label ?lineLabel .
          OPTIONAL { ?t g:termInDomain ?d }
        } GROUP BY ?domain ?bian ?fit ORDER BY ?domain""",
    "private_terms": """
        SELECT ?domain (COUNT(?t) AS ?terms) WHERE {
          ?d g:domainServes ?l ; rdfs:label ?domain . ?l rdfs:label "Private Banking" .
          OPTIONAL { ?t g:termInDomain ?d }
          FILTER NOT EXISTS { ?d g:domainServes ?other . ?other rdfs:label "Commercial Banking" }
        } GROUP BY ?domain ORDER BY ?domain""",
    "tables": """
        SELECT ?table ?physical (COUNT(?f) AS ?fields) WHERE {
          ?t a g:Table ; rdfs:label ?table ; g:physicalType ?physical .
          OPTIONAL { ?f g:inTable ?t }
        } GROUP BY ?table ?physical ORDER BY ?table""",
    "types": """
        SELECT ?type (COUNT(?f) AS ?fields) WHERE {
          ?f a g:Field ; g:logicalType ?type .
        } GROUP BY ?type ORDER BY DESC(?fields) ?type""",
    "no_description": """
        SELECT ?field WHERE {
          ?f a g:Field ; rdfs:label ?field .
          FILTER NOT EXISTS { ?f g:description ?d }
        } ORDER BY ?field""",
    "contracts": """
        SELECT ?contract ?api ?version ?status WHERE {
          ?c a g:DataContract ; rdfs:label ?contract ; g:apiVersion ?api ;
             g:version ?version ; g:status ?status .
        }""",
    "service_levels": """
        SELECT ?product ?level ?value WHERE {
          ?p g:promises ?s ; rdfs:label ?product . ?s rdfs:label ?level ; g:slaValue ?value .
        } ORDER BY ?level""",
    "no_load_stamp": """
        SELECT ?table WHERE {
          ?t a g:Table ; rdfs:label ?table .
          FILTER NOT EXISTS { ?f g:inTable ?t ; rdfs:label ?l . FILTER(STRENDS(?l, ".load_id")) }
        } ORDER BY ?table""",
    "operational_held": """
        SELECT (COUNT(?r) AS ?runs) WHERE { ?r a g:LoadRun }""",
    "decisions_held": """
        SELECT (COUNT(?d) AS ?decisions) WHERE { ?d a g:ApprovalDecision }""",
    # lineage
    "flows": """
        SELECT ?flow ?evidence (COUNT(?m) AS ?columns) WHERE {
          ?f a g:DataFlow ; rdfs:label ?flow ; g:evidence ?evidence .
          OPTIONAL { ?m g:inFlow ?f }
        } GROUP BY ?flow ?evidence ORDER BY ?flow""",
    "uses": """
        SELECT ?use (COUNT(?m) AS ?columns) WHERE {
          ?m a g:ColumnMapping ; g:use ?use .
        } GROUP BY ?use ORDER BY DESC(?columns) ?use""",
    "no_lineage": """
        SELECT ?field ?tag WHERE {
          ?f a g:Field ; rdfs:label ?field ; g:classifiedAs ?t . ?t rdfs:label ?tag .
          FILTER NOT EXISTS { ?f g:fedBy ?m }
        } ORDER BY DESC(?tag) ?field""",
    "cde_no_lineage": """
        SELECT ?cde ?field WHERE {
          ?f g:identifiedAs ?c ; rdfs:label ?field . ?c rdfs:label ?cde .
          FILTER NOT EXISTS { ?f g:fedBy ?m }
        } ORDER BY ?cde""",
    "systems_not_sending": """
        SELECT ?system ?type ?owner WHERE {
          ?s a g:System ; rdfs:label ?system ; g:systemType ?type ; g:systemOwnedBy ?r .
          ?r rdfs:label ?owner .
          FILTER NOT EXISTS { ?f g:flowFrom ?s }
        } ORDER BY ?system""",
    # quality
    "dimensions": """
        SELECT ?dimension ?inSop (COUNT(?c) AS ?checks) WHERE {
          ?d a g:QualityDimension ; rdfs:label ?dimension ; g:inProcedure ?inSop .
          OPTIONAL { ?c g:measures ?d }
        } GROUP BY ?dimension ?inSop ORDER BY DESC(?inSop) ?dimension""",
    "rules_no_check": """
        SELECT ?rule ?how WHERE {
          ?r a g:QualityRule ; rdfs:label ?rule ; g:check ?how .
          FILTER(?how IN ("automatic", "partly"))
          FILTER NOT EXISTS { ?r g:implementedBy ?c }
        } ORDER BY ?rule""",
    "checks_no_dimension": """
        SELECT ?check WHERE {
          ?c a g:QualityCheck ; rdfs:label ?check .
          FILTER NOT EXISTS { ?c g:measures ?d }
        } ORDER BY ?check""",
    "incidents": """
        SELECT (COUNT(?i) AS ?incidents) WHERE { ?i a g:DQIncident }""",
    "expectations": """
        SELECT ?field ?dimension ?rule ?severity ?check WHERE {
          ?e a g:QualityExpectation ; g:expectsOn ?f ; g:forDimension ?d ; g:statedBy ?r .
          ?f rdfs:label ?field . ?d rdfs:label ?dimension . ?r rdfs:label ?rule .
          OPTIONAL { ?e g:severity ?severity }
          OPTIONAL { ?e g:testedBy ?c . ?c rdfs:label ?check }
        } ORDER BY ?field ?dimension ?rule ?check""",
    "attribute_checks": """
        SELECT ?field ?dimension ?check WHERE {
          ?c g:checksField ?f ; g:measures ?d ; rdfs:label ?check .
          ?f rdfs:label ?field . ?d rdfs:label ?dimension
        } ORDER BY ?field ?dimension ?check""",
    "table_checks": """
        SELECT ?table ?dimension ?check WHERE {
          ?c g:onTable ?table ; g:measures ?d ; rdfs:label ?check .
          ?d rdfs:label ?dimension
        } ORDER BY ?table ?dimension ?check""",
}


def run_query(graph, namespace, query):
    text = PREFIX.format(namespace=namespace) + query
    return [[None if v is None else str(v) for v in row] for row in graph.query(text)]


STATE_NAMES = {"tested": "asked and tested", "asked": "asked, not tested",
               "extra": "tested, not asked", "none": "neither"}


def quality_matrix(results, data):
    """Per attribute and per dimension: what documents ask, and what tests it.

    Computed from the query results, so it shows only what the graph holds.
    """
    alias = data["concepts"].get("dimension_aliases", {})
    six = [d.lower() for d in data["concepts"]["dimensions"]]
    fix = lambda d: alias.get(d.lower(), d.lower())
    cells = {}
    for field, dim, rule, severity, check in results["expectations"]:
        cell = cells.setdefault((field, fix(dim)), {"rules": {}, "tests": set(), "table": set()})
        cell["rules"][rule.split(":")[0]] = severity or ""
        if check:
            cell["tests"].add(check)
    own = {}
    for field, dim, check in results["attribute_checks"]:
        own.setdefault((field, fix(dim)), set()).add(check)
    tables = {}
    for table_name, dim, check in results["table_checks"]:
        tables.setdefault((table_name, fix(dim)), set()).add(check)
    rows = []
    for table_spec in data["contract"]["schema"]:
        for field in table_spec["properties"]:
            name = f"{table_spec['name']}.{field['name']}"
            row = {"field": name, "table": table_spec["name"], "dims": {}}
            for dim in six:
                cell = cells.get((name, dim), {"rules": {}, "tests": set()})
                tests = sorted(cell["tests"] | own.get((name, dim), set()))
                asked = bool(cell["rules"])
                state = ("tested" if asked and tests else "asked" if asked
                         else "extra" if tests else "none")
                row["dims"][dim] = {"state": state, "rules": cell["rules"], "tests": tests,
                                    "table": sorted(tables.get((table_spec["name"], dim), []))}
            rows.append(row)
    # every dimension used by a check, one of the six or not
    unknown = sorted({x[1].lower() for x in results["attribute_checks"] + results["table_checks"]}
                     - set(six))
    product = [[r["id"], r["quality"]["dimension"], r["quality"].get("severity", ""),
                r["today"]["state"]]
               for r, *_ in all_rules(data)
               if r.get("quality", {}).get("scope", {}).get("product")]
    return {"dimensions": six, "rows": rows, "unknown": unknown, "product": product}


def matrix_questions(r):
    """The attribute-level quality questions, from the quality matrix."""
    m = r["matrix"]
    rows = m["rows"]
    count = lambda state, dim: sum(1 for x in rows if x["dims"][dim]["state"] == state)
    none_at_all = [[x["field"]] for x in rows
                   if all(c["state"] in ("none", "extra") for c in x["dims"].values())
                   and not any(c["state"] == "extra" for c in x["dims"].values())]
    asked_not_tested = [[x["field"], dim, ", ".join(sorted(c["rules"])),
                         ", ".join(sorted(set(v for v in c["rules"].values() if v))) or "none stated",
                         ", ".join(c["table"]) or "none"]
                        for x in rows for dim, c in x["dims"].items() if c["state"] == "asked"]
    extra = [[x["field"], dim, ", ".join(c["tests"])]
             for x in rows for dim, c in x["dims"].items() if c["state"] == "extra"]
    per_dim = [[dim.capitalize(), str(count("tested", dim) + count("asked", dim)),
                str(count("tested", dim)), str(count("extra", dim))] for dim in m["dimensions"]]
    asked = sum(count("tested", d) + count("asked", d) for d in m["dimensions"])
    tested = sum(count("tested", d) for d in m["dimensions"])
    return [
        ("Which attributes have no quality expectation from any document?",
         f"{plural(len(none_at_all), 'attribute has', 'attributes have')} none, of {len(rows)}."
         " The documents ask for quality on critical data elements, required fields and a few named fields only.",
         ["Attribute"], none_at_all),
        ("For each dimension, how many attributes are asked about, and how many are tested?",
         f"{asked} expectations on attributes; {tested} have a check that tests them.",
         ["Dimension", "Attributes asked about", "Asked and tested", "Tested but not asked"], per_dim),
        ("Which expectations have no check that tests them?",
         f"{plural(len(asked_not_tested), 'expectation has', 'expectations have')} no check."
         " A check on the whole table may exist but does not look at this attribute.",
         ["Attribute", "Dimension", "Rules", "Severity", "Table-level check"], asked_not_tested),
        ("Which attribute checks does no document ask for?",
         "These checks are in the contract but no drafted rule asks for them.",
         ["Attribute", "Dimension", "Checks"], extra),
        ("Which rules ask for quality of the whole product, not one attribute?",
         "These are product gates; the matrix does not count them against attributes.",
         ["Rule", "Dimension", "Severity", "Where we are"], m["product"]),
    ]


def answers(graph, namespace, data=None):
    found = {n: run_query(graph, namespace, q) for n, q in QUERIES.items()}
    if data is not None:
        found["matrix"] = quality_matrix(found, data)
    # GROUP_CONCAT has no order; sort it so the page is the same every run
    for row in found["domains"]:
        row[4] = ", ".join(sorted(row[4].split(", ")))
    return found


def plural(n, one, many):
    return f"{n} {one if n == 1 else many}"


def sections(results):
    """[(area id, [(question, short answer, headers, rows)])] from the query results."""
    r = results
    unmet = sum(int(x[2]) for x in r["documents"] if x[1] != "met")
    total = sum(int(x[2]) for x in r["documents"])
    proposed = sum(int(x[2]) for x in r["terms"] if x[1] == "proposed")
    all_terms = sum(int(x[2]) for x in r["terms"])
    top = sum(int(x[1]) for x in r["by_tag"]
              if x[0] in ("RESTRICTED-PRIVATE-VIP", "MNPI-WALLED"))
    tagged = sum(int(x[1]) for x in r["by_tag"])
    extra = [x[0] for x in r["dimensions"] if x[1] == "false"]
    empty = [x[0] for x in r["dimensions"] if x[2] == "0" and x[1] == "true"]
    incidents = int(r["incidents"][0][0])
    mapped = len(r["no_lineage"])
    return [
        ("ownership", [
            ("Which published fields have no business term?",
             f"{plural(len(r['no_term']), 'field', 'fields')}. B239-03 and STD-12 ask for none.",
             ["Field"], r["no_term"]),
            ("Which of them are more sensitive than internal?",
             f"{plural(len(r['sensitive_no_term']), 'field is', 'fields are')}"
             " tagged above INTERNAL and has no term."
             if len(r["sensitive_no_term"]) == 1 else
             f"{plural(len(r['sensitive_no_term']), 'field is', 'fields are')}"
             " tagged above INTERNAL and have no term.",
             ["Field", "Tag"], r["sensitive_no_term"]),
            ("How many fields carry each classification tag?",
             f"{tagged} fields carry a tag; "
             + ("none carries" if not top else f"{top} carry")
             + " RESTRICTED-PRIVATE-VIP or MNPI-WALLED.",
             ["Tag", "Fields"], r["by_tag"]),
            ("Who owns the glossary terms, and how many are approved?",
             f"{proposed} of {all_terms} terms are still proposed.",
             ["Owner role", "Status", "Terms"], r["terms"]),
            ("How far has each source document been met?",
             f"{unmet} of {total} rules are not met yet.",
             ["Document", "Where we are", "Rules"], r["documents"]),
            ("Which role owns the most rules?",
             "Owner roles are proposals; no one has confirmed them.",
             ["Owner role", "Rules"], r["rule_owners"]),
        ]),
        ("metadata", [
            ("Business: which critical data elements have no business term?",
             "None: every critical data element in the contract has a term."
             if not r["cde_no_term"] else
             f"{plural(len(r['cde_no_term']), 'critical data element has', 'critical data elements have')} no term.",
             ["CDE", "Field"], r["cde_no_term"]),
            ("Business: which data domains exist, and which business lines do they serve?",
             f"{len(r['domains'])} domains. BIAN fit is strong for some and unchecked or absent for others.",
             ["Domain", "BIAN anchor", "BIAN fit", "Terms", "Serves"], r["domains"]),
            ("Business: which domains serve Private Banking only?",
             "These are the places where the one-way visibility rule (STD-04) matters most.",
             ["Domain", "Terms"], r["private_terms"]),
            ("Technical: which tables does the product hold?",
             f"{len(r['tables'])} tables, {sum(int(x[2]) for x in r['tables'])} published fields in all.",
             ["Table", "Physical type", "Fields"], r["tables"]),
            ("Technical: which data types do the fields use?",
             "Types as the contract declares them.",
             ["Logical type", "Fields"], r["types"]),
            ("Technical: which fields have no description?",
             "Every field has a description." if not r["no_description"] else
             f"{plural(len(r['no_description']), 'field has', 'fields have')} no description.",
             ["Field"], r["no_description"]),
            ("Technical: which contract describes the product?",
             f"{plural(len(r['contracts']), 'contract', 'contracts')}, status {', '.join(sorted({x[3] for x in r['contracts']}))}.",
             ["Contract", "Standard version", "Contract version", "Status"], r["contracts"]),
            ("Operational: which service levels does the product promise?",
             "The freshness promise is still an open decision.",
             ["Product", "Service level", "Value"], r["service_levels"]),
            ("Operational: which tables carry no load ID?",
             "Every table carries a load ID." if not r["no_load_stamp"] else
             f"{plural(len(r['no_load_stamp']), 'table carries', 'tables carry')} no load ID, so its rows cannot be traced to a load.",
             ["Table"], r["no_load_stamp"]),
            ("Operational: how many load runs and approval decisions are held here?",
             f"{r['operational_held'][0][0]} load runs and {r['decisions_held'][0][0]} approval decisions. "
             "Load runs live in the spike database and approvals in the portal; this graph does not read them yet.",
             ["Load runs"], r["operational_held"]),
        ]),
        ("lineage", [
            ("Which flows are held, and how well are they evidenced?",
             (f"All {len(r['flows'])} flows are only declared by a person; none is observed or confirmed from the data."
              if all(x[1] == "declared" for x in r["flows"]) else
              f"{sum(x[1] != 'declared' for x in r['flows'])} of {len(r['flows'])} flows are more than declared."),
             ["Flow", "Evidence", "Column mappings"], r["flows"]),
            ("How is each published field made: copied, matched or calculated?",
             "Matched columns only find the client; copied and calculated ones carry content.",
             ["Use", "Column mappings"], r["uses"]),
            ("Which published fields have no lineage at all?",
             f"{mapped} fields are fed by no column mapping. STD-07 and STD-11 ask for complete lineage.",
             ["Field", "Tag"], r["no_lineage"]),
            ("Which critical data elements have no lineage?",
             "None." if not r["cde_no_lineage"] else
             f"{plural(len(r['cde_no_lineage']), 'critical data element has', 'critical data elements have')} no lineage. These matter most to STD-11.",
             ["CDE", "Field"], r["cde_no_lineage"]),
            ("Which systems send nothing on?",
             "These are the end points of the declared lineage.",
             ["System", "Type", "Owner role"], r["systems_not_sending"]),
        ]),
        ("quality", [
            ("How many checks measure each quality dimension?",
             (f"The contract uses {', '.join(extra)}, which is not one of the six. " if extra else "")
             + (f"No check measures {', '.join(empty)}." if empty else "Every dimension has a check."),
             ["Dimension", "One of the six", "Checks"], r["dimensions"]),
            ("Which rules a program could test have no check?",
             "These are the rules marked automatic or partly with nothing implementing them.",
             ["Rule", "Check type"], r["rules_no_check"]),
            ("Which checks measure no dimension?",
             "The checks program does not say which dimension each check measures, so no score can be built.",
             ["Check"], r["checks_no_dimension"]),
        ] + (matrix_questions(r) if "matrix" in r else []) + [
            ("How many quality incidents are held?",
             f"{incidents}. The procedure defines severities and service times, but nothing records an incident yet.",
             ["Incidents"], r["incidents"]),
        ]),
    ]


def diagram(concepts, area, held):
    """One area as an SVG drawing; each relation is a straight arrow.

    A dashed box is a concept with no instances in the graph yet.
    """
    width, height = 200, 56
    boxes = {c["id"]: dict(c, position=c["positions"][area])
             for c in concepts["concepts"] if area in c["positions"]}
    bottom = max(b["position"][1] for b in boxes.values()) + height + 30
    centre = lambda b: (b["position"][0] + width / 2, b["position"][1] + height / 2)

    def edge(a, b):
        """Where the line between two box centres leaves a, and meets b."""
        (ax, ay), (bx, by) = centre(a), centre(b)
        dx, dy = bx - ax, by - ay

        def clip(cx, cy, sx, sy):
            scale = min((width / 2) / abs(sx) if sx else 1e9,
                        (height / 2) / abs(sy) if sy else 1e9)
            return cx + sx * scale, cy + sy * scale
        return clip(ax, ay, dx, dy), clip(bx, by, -dx, -dy)

    wide = max(960, max(b["position"][0] for b in boxes.values()) + width + 40)
    out = [f'<svg viewBox="0 0 {wide} {bottom}" role="img" aria-label="{html.escape(area)}">',
           '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5"'
           ' markerWidth="7" markerHeight="7" orient="auto">'
           '<path d="M0 0L10 5L0 10z" class="solid"/></marker></defs>']
    shifts, pairs = {}, {}
    for item in concepts["properties"]:
        if area not in item.get("area", ["ownership"]):
            continue
        a, b = boxes[item["domain"]], boxes[item["range"]]
        (x1, y1), (x2, y2) = edge(a, b)
        # two relations between the same boxes run side by side
        pair = tuple(sorted((item["domain"], item["range"])))
        slot = pairs[pair] = pairs.get(pair, -1) + 1
        length = max(((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5, 1)
        ox = oy = 0
        if slot:
            ox, oy = -(y2 - y1) / length * 9, (x2 - x1) / length * 9
            if item["domain"] != pair[0]:
                ox, oy = -ox, -oy
        x1, y1, x2, y2 = x1 + ox, y1 + oy, x2 + ox, y2 + oy
        out.append(f'<polyline points="{x1:.0f},{y1:.0f} {x2:.0f},{y2:.0f}"'
                   ' marker-end="url(#arrow)"/>')
        at = item.get("label_at", 0.5)
        mx, my = x1 + (x2 - x1) * at, y1 + (y2 - y1) * at
        key = (round(mx / 40), round(my / 40))
        shifts[key] = shifts.get(key, -1) + 1
        out.append(f'<text x="{mx:.0f}" y="{my - 8 + 16 * shifts[key]:.0f}"'
                   f' class="rel" text-anchor="middle">{html.escape(item["label"])}</text>')
    for box in boxes.values():
        x, y = box["position"]
        state = ("box" if box["id"] in held else "empty") + (
            f" {box['kind']}" if box.get("kind") else "")
        out.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}"'
                   f' rx="8" class="{state}"/>')
        out.append(f'<text x="{x + 100}" y="{y + 34}" class="name">'
                   f'{html.escape(box["label"])}</text>')
    out.append("</svg>")
    return "\n".join(out)


STYLE = bo.STYLE + """
rect.empty { fill: none; stroke: #8888; stroke-width: 1.5; stroke-dasharray: 6 4; }
rect.technical { fill: #16a34a1f; stroke: #16a34a; } rect.operational { fill: #9333ea1f; stroke: #9333ea; }
rect.empty.technical, rect.empty.operational, rect.empty.business { fill: none; }
.key span { display: inline-block; padding: 2px 10px; margin-right: 8px; border-radius: 6px; border: 1px solid; }
.key .business { border-color: #2563eb; } .key .technical { border-color: #16a34a; } .key .operational { border-color: #9333ea; }
"""


def held_concepts(facts, namespace):
    G = Namespace(namespace)
    return {str(o).split("#")[1] for o in facts.objects(None, RDF.type)
            if str(o).startswith(namespace)}


def nav(concepts, here):
    links = [f'<a href="{a["id"]}.html">{html.escape(a["title"])}</a>' if a["id"] != here
             else f'<b>{html.escape(a["title"])}</b>' for a in concepts["areas"]]
    return '<p class="nav"><a href="governance.html">All areas</a> | ' + " | ".join(links) + "</p>"


def table(headers, rows):
    out = ["<table><tr>" + "".join(f"<th>{html.escape(h)}</th>" for h in headers) + "</tr>"]
    out += ["<tr>" + "".join(f"<td>{html.escape(v or '')}</td>" for v in row) + "</tr>"
            for row in rows]
    return out + ["</table>"]


def head(title, concepts, here):
    return ["<!doctype html>", '<html lang="en"><head><meta charset="utf-8">',
            f"<title>{html.escape(title)}</title>",
            f"<style>{STYLE}.nav {{ font-size: 14px; }}</style></head><body>",
            f"<h1>{html.escape(title)}</h1>", nav(concepts, here),
            '<p class="note">Draft. Concepts and restrictions are proposals that no owner'
            " has approved. The restrictions are statements; the questions below are"
            " queries over what the contract, glossary, source register and rule"
            " registers hold today. A dashed box is a concept with nothing recorded"
            " yet. The DAMA-DMBOK area on each concept is the drafter's reading,"
            " not checked against the book.</p>"]


def page(data, results, held, area):
    """One area's page: its picture, its questions, its restrictions and concepts."""
    concepts = data["concepts"]
    titles = {a["id"]: a["title"] for a in concepts["areas"]}
    mine = [c for c in concepts["concepts"] if area in c["positions"]]
    ids = {c["id"] for c in mine}
    props = {p["id"] for p in concepts["properties"]
             if area in p.get("area", ["ownership"])}
    out = head(f"Ontology graph: {titles[area]}", concepts, area)
    out.append(diagram(concepts, area, held))
    if area == "metadata":
        out.append('<p class="key"><span class="business">Business metadata</span>'
                   '<span class="technical">Technical metadata</span>'
                   '<span class="operational">Operational metadata</span>'
                   " Shared boxes (published field, data product, owner role) are plain.</p>")
    out.append("<p>The graphs share one set of names. Loaded together they answer"
               " questions that cross areas, as some of those below do.</p>")
    for title, summary, headers, rows in dict(sections(results))[area]:
        out += [f"<h3>{html.escape(title)}</h3>",
                f'<p class="answer">{html.escape(summary)}</p>']
        if rows and any(any(v for v in row) for row in rows):
            out += table(headers, rows)
    if area == "quality":
        out.append('<p><b><a href="quality-matrix.html">Quality at attribute level</a></b>:'
                   " every attribute against the six dimensions.</p>")
    if area == "lineage":
        out.append('<p><b><a href="lineage-trace.html">Trace a field</a></b>: pick any published'
                   " field and see where it comes from.</p>")
        states = {r["id"]: r["today"]["state"] for r, *_ in all_rules(data)}
        out += [
            "<h2>Which rules cover which part of the lineage area</h2>",
            "<p>A row with no rule is a part the three documents give no obligation for.</p>"
        ] + table(["Part of the ontology", "Rules", "Where we are", "Note"], [
            [row["element"], ", ".join(row["rules"]) or "none",
             ", ".join(f"{r}: {states[r]}" for r in row["rules"]) or "no rule", row["note"]]
            for row in concepts["coverage"]])
    out += ["<h2>Restrictions</h2>"] + table(
        ["Restriction, as proposed", "Drafted rules that say the same"],
        [[r["meaning"], ", ".join(r["from"]) or "none: new here"]
         for r in concepts["rules"] if r["concept"] in ids and r["property"] in props])
    out += ["<h2>Concepts and DAMA knowledge areas</h2>"] + table(
        ["Concept", "DAMA-DMBOK area", "Meaning"],
        [[c["label"], c["dama"], c["meaning"]] for c in mine])
    out.append("</body></html>")
    return "\n".join(out) + "\n"



TRACE_QUERIES = {
    "fields": """
        SELECT ?field ?table ?type ?required ?tag ?description WHERE {
          ?f a g:Field ; rdfs:label ?field ; g:inTable ?t ; g:logicalType ?type ;
             g:required ?required ; g:classifiedAs ?c . ?t rdfs:label ?table .
          ?c rdfs:label ?tag .
          OPTIONAL { ?f g:description ?description }
        } ORDER BY ?field""",
    "cde": """
        SELECT ?field ?cde WHERE { ?f g:identifiedAs ?c ; rdfs:label ?field . ?c rdfs:label ?cde }""",
    "terms": """
        SELECT ?field ?term ?status ?owner WHERE {
          ?f g:boundTo ?t ; rdfs:label ?field . ?t rdfs:label ?term ; g:status ?status ;
             g:termOwnedBy ?r . ?r rdfs:label ?owner
        } ORDER BY ?field ?term""",
    "mappings": """
        SELECT ?field ?column ?use ?calculation ?flow ?evidence ?from ?fromOwner ?to ?toOwner WHERE {
          ?f g:fedBy ?m ; rdfs:label ?field .
          ?m g:use ?use ; g:inFlow ?fl ; g:fromColumn ?c . ?c rdfs:label ?column .
          OPTIONAL { ?m g:calculation ?calculation }
          ?fl rdfs:label ?flow ; g:evidence ?evidence ; g:flowFrom ?s ; g:flowTo ?t .
          ?s rdfs:label ?from ; g:systemOwnedBy ?r1 . ?r1 rdfs:label ?fromOwner .
          ?t rdfs:label ?to ; g:systemOwnedBy ?r2 . ?r2 rdfs:label ?toOwner .
        } ORDER BY ?field ?column""",
    "rules": """
        SELECT ?field ?rule ?how ?state WHERE {
          ?r g:appliesTo ?f ; rdfs:label ?rule ; g:check ?how ; g:today ?state .
          ?f rdfs:label ?field
        } ORDER BY ?field ?rule""",
    "consumers": """
        SELECT (COUNT(?c) AS ?consumers) WHERE { ?c a g:Consumer }""",
}


def traces(graph, namespace):
    """{field: everything the graph says about where it comes from}, in field order."""
    found = {n: run_query(graph, namespace, q) for n, q in TRACE_QUERIES.items()}
    out = {}
    for field, table, kind, required, tag, description in found["fields"]:
        out[field] = {"table": table, "type": kind, "required": required, "tag": tag,
                      "description": description or "", "cde": [], "terms": [],
                      "mappings": [], "rules": []}
    for field, cde in found["cde"]:
        out[field]["cde"].append(cde)
    for field, *rest in found["terms"]:
        out[field]["terms"].append(rest)
    for field, *rest in found["mappings"]:
        out[field]["mappings"].append(rest)
    for field, *rest in found["rules"]:
        out[field]["rules"].append(rest)
    return out, int(found["consumers"][0][0])


def verdicts(trace, consumers):
    """(question, answer, rules) rows: what each lineage restriction says of this field."""
    maps = trace["mappings"]
    owned = bool(maps) and all(m[6] and m[8] for m in maps)
    evidence = sorted({m[4] for m in maps})
    return [
        ("Fed by at least one column mapping", "yes" if maps else "NO: no lineage held", "STD-07, STD-11"),
        ("Each mapping starts at one source column", "yes" if maps else "no mapping to test", "STD-15"),
        ("Sending and receiving systems have an owner role", "yes" if owned else "no mapping to test", "STD-11"),
        ("Flow evidence", ", ".join(evidence) + " (a person wrote it down; no program observed it)"
         if maps else "none", "STD-07"),
        ("Trace ends at an authoritative source", "cannot be tested: no system is marked authoritative", "STD-16"),
        ("Trace can be shown as of a past date", "no: flows carry no start or end dates", "SOP-19"),
        ("Downstream consumers listed", f"{consumers} held" + (": none to list" if not consumers else ""), "SOP-17"),
    ]


def trace_page(data, graph, matrix):
    concepts = data["concepts"]
    found, consumers = traces(graph, concepts["namespace"])
    order = sorted(found, key=lambda f: (not found[f]["mappings"], f))
    first = "client_360.exposure_total" if "client_360.exposure_total" in found else order[0]
    out = head("Trace a field", concepts, "lineage")
    out += ['<p>Pick a published field to see where it comes from, how it is made, who owns each end,'
            ' and what the lineage rules say about it. Fields that have a trace come first.</p>',
            '<p><select id="pick" aria-label="Field">'
            + "".join(f'<option value="{html.escape(f)}"{" selected" if f == first else ""}>'
                      f'{html.escape(f)}{"" if found[f]["mappings"] else " (no lineage)"}</option>'
                      for f in order) + "</select></p>"]
    for field in order:
        t = found[field]
        out.append(f'<section class="trace" data-field="{html.escape(field)}"'
                   + ("" if field == first else " hidden") + ">")
        out.append(f"<h2>{html.escape(field)}</h2>")
        out += table(["Table", "Type", "Required", "Classification", "Critical data element", "Description"],
                     [[t["table"], t["type"], t["required"], t["tag"],
                       ", ".join(t["cde"]) or "no", t["description"]]])
        out.append("<h3>Business meaning</h3>")
        out += (table(["Term", "Status", "Owner role"], t["terms"]) if t["terms"]
                else ["<p>No business term is bound to this field.</p>"])
        out.append("<h3>Where it comes from</h3>")
        if t["mappings"]:
            out += table(["Source column", "Use", "Calculation", "Flow", "Evidence",
                          "Sending system (owner)", "Receiving system (owner)"],
                         [[m[0], m[1], m[2] or "", m[3], m[4], f"{m[5]} ({m[6]})",
                           f"{m[7]} ({m[8]})"] for m in t["mappings"]])
            out.append("<p>A <b>matched</b> column only finds the client; a <b>copied</b> or"
                       " <b>calculated</b> one carries the content.</p>")
        else:
            out.append("<p><b>No column mapping feeds this field.</b> Its lineage is not held.</p>")
        out.append("<h3>What the lineage restrictions say</h3>")
        out += table(["Check", "Result", "Rules"], verdicts(t, consumers))
        out.append("<h3>Rules that name this field</h3>")
        out += (table(["Rule", "Checked by", "Where we are"], t["rules"]) if t["rules"]
                else ["<p>No drafted rule names this field.</p>"])
        out.append("<h3>Quality expected of this attribute</h3>")
        qrow = next(x for x in matrix["rows"] if x["field"] == field)
        out += table(["Dimension", "What the documents ask", "Tested by", "Table-level check"],
                     [[d.capitalize(),
                       ", ".join(f"{r} ({v})" if v else r for r, v in sorted(c["rules"].items())) or "nothing",
                       ", ".join(c["tests"]) or ("NOT TESTED" if c["rules"] else ""),
                       ", ".join(c["table"])]
                      for d, c in qrow["dims"].items()])
        out.append("</section>")
    out.append("<script>const pick = document.getElementById('pick');"
               "function show() { document.querySelectorAll('.trace').forEach(s => "
               "s.hidden = s.dataset.field !== pick.value); }"
               "pick.addEventListener('change', show); show();</script>")
    out.append("</body></html>")
    return "\n".join(out) + "\n"


MATRIX_STYLE = """
.matrix td, .matrix th { font-size: 13px; vertical-align: top; }
.tested, .asked, .extra { color: #111; }
.tested { background: #bfe5c5; } .asked { background: #f6d58f; }
.extra { background: #bcd4f2; } .none { color: #888; }
.key span { color: #111; padding: 2px 8px; margin-right: 8px; border-radius: 3px; }
"""


def cell_html(cell):
    words = {"tested": "asked, tested", "asked": "asked, NOT tested",
             "extra": "tested, not asked", "none": "-"}
    lines = [words[cell["state"]]]
    if cell["rules"]:
        lines.append(", ".join(f"{r} ({v})" if v else r for r, v in sorted(cell["rules"].items())))
    if cell["tests"]:
        lines.append("by " + ", ".join(cell["tests"]))
    elif cell["state"] == "asked" and cell["table"]:
        lines.append("table-level only: " + ", ".join(cell["table"]))
    return f'<td class="{cell["state"]}">' + "<br>".join(html.escape(x) for x in lines) + "</td>"


def quality_page(data, results):
    """Every attribute of every table against the six dimensions."""
    concepts = data["concepts"]
    m = results["matrix"]
    out = head("Quality at attribute level", concepts, "quality")
    out.append(f"<style>{MATRIX_STYLE}</style>")
    out.append("<p>Each row is a published attribute; each column is one of the six dimensions"
               " from SOP-002 section 3. A cell says what the supplied documents ask of the"
               " attribute (rule and severity) and which check tests it. Severity shown as"
               " (none) is not stated by the document.</p>")
    out.append('<p class="key"><span class="tested">asked, tested</span>'
               '<span class="asked">asked, not tested</span>'
               '<span class="extra">tested, not asked</span> - neither</p>')
    if m["unknown"]:
        names = [f"{u} (read as {data['concepts']['dimension_aliases'].get(u, 'no dimension')})"
                 for u in m["unknown"]]
        out.append(f"<p>Checks also use {', '.join(names)}, which is not one of the six."
                   " The reading is a proposal in the concept file; nobody has confirmed it.</p>")
    for table_spec in data["contract"]["schema"]:
        out.append(f"<h2>{html.escape(table_spec['name'])}</h2>")
        out.append('<table class="matrix"><tr><th>Attribute</th>'
                   + "".join(f"<th>{d.capitalize()}</th>" for d in m["dimensions"]) + "</tr>")
        for row in m["rows"]:
            if row["table"] != table_spec["name"]:
                continue
            out.append(f"<tr><td>{html.escape(row['field'].split('.', 1)[1])}</td>"
                       + "".join(cell_html(row["dims"][d]) for d in m["dimensions"]) + "</tr>")
        out.append("</table>")
    if m["product"]:
        out.append("<h2>Product-level rules</h2>")
        out += table(["Rule", "Dimension", "Severity", "Where we are"], m["product"])
    out.append("</body></html>")
    return "\n".join(out) + "\n"


def index(data):
    concepts = data["concepts"]
    out = head("Governance metadata ontology", concepts, "")
    out += ["<p>Four ontology graphs, one for each area. Each has its own ontology file,"
            " instance graph and page, and they share names, so they can be loaded together.</p>"]
    rows = []
    for a in concepts["areas"]:
        n = sum(1 for c in concepts["concepts"] if a["id"] in c["positions"])
        rows.append([a["title"], str(n), f"{a['id']}-ontology.ttl",
                     f"{a['id']}-graph.ttl", f"{a['id']}.html"])
    out += table(["Area", "Concepts", "Ontology", "Instances", "Page"], rows)
    out.append("</body></html>")
    return "\n".join(out) + "\n"


def outputs(data):
    namespace = data["concepts"]["namespace"]
    ontology, facts = build_graphs(data)
    results = answers(ontology + facts, namespace, data)
    held = held_concepts(facts, namespace)
    files = {}
    for a in data["concepts"]["areas"]:
        part_ontology, part_facts = build_graphs(data, a["id"])
        files[f"{a['id']}-ontology.ttl"] = part_ontology.serialize(format="turtle")
        files[f"{a['id']}-graph.ttl"] = part_facts.serialize(format="turtle")
        files[f"{a['id']}.html"] = page(data, results, held, a["id"])
    files["lineage-trace.html"] = trace_page(data, ontology + facts, results["matrix"])
    files["quality-matrix.html"] = quality_page(data, results)
    files["governance.html"] = index(data)
    return files, results


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the governance ontology.")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    data = load_inputs()
    errors = input_errors(data)
    if errors:
        print(f"{len(errors)} error(s)")
        for error in errors:
            print(f"  - {error}")
        return 1
    files, results = outputs(data)
    stale = []
    OUT.mkdir(exist_ok=True)
    for name, content in files.items():
        path = OUT / name
        if args.check:
            if not path.exists() or path.read_text(encoding="utf-8") != content:
                stale.append(name)
        else:
            path.write_text(content, encoding="utf-8")
    for area, questions in sections(results):
        print(area)
        for title, summary, *_rest in questions:
            print(f"  {title}\n    {summary}")
    if stale:
        print("Out of date: " + ", ".join(stale))
        return 1
    print(f"Files {'are current' if args.check else 'written'} in {OUT.name}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
