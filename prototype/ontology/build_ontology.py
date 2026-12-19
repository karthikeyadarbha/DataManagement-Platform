"""Build the ontology thin slice and answer its test questions.

Reads the concepts, glossary, model and contract, writes OWL and SKOS files in
Turtle, answers four questions with SPARQL and writes a page to show them.
Run with --check to fail if any generated file is out of date.

The OWL rules are statements about the business. Nothing here runs a reasoner
or checks data against them.
"""

import argparse
import html
import sys
from pathlib import Path

import yaml
from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import OWL, RDF, RDFS, SKOS, XSD

HERE = Path(__file__).resolve().parent
OUT = HERE / "generated"
INPUTS = {
    "concepts": HERE / "customer.concepts.yaml",
    "glossary": HERE.parent / "model" / "customer.glossary.yaml",
    "model": HERE.parent / "model" / "customer.model.yaml",
    "contract": HERE.parent / "contract" / "customer.odcs.yaml",
}
CARDINALITY = {
    "exactly": OWL.qualifiedCardinality,
    "min": OWL.minQualifiedCardinality,
    "max": OWL.maxQualifiedCardinality,
}


def load_inputs():
    return {
        name: yaml.safe_load(path.read_text(encoding="utf-8"))
        for name, path in INPUTS.items()
    }


def domain_of(term, concepts):
    for domain in concepts["domains"]:
        if term.get("cde") in domain["cdes"]:
            return domain["id"]
    return concepts["term_domains"].get(term["id"])


def input_errors(data):
    """References that point at something that does not exist."""
    concepts, glossary, model = data["concepts"], data["glossary"], data["model"]
    ids = {c["id"] for c in concepts["concepts"]}
    terms = {t["id"] for t in glossary["terms"]}
    entities = {e["name"] for e in model["entities"]}
    questions = {q["id"] for q in model["open_questions"]}
    properties = {p["id"] for p in concepts["properties"]}
    errors = []
    for concept in concepts["concepts"]:
        name = concept["id"]
        if concept.get("parent") and concept["parent"] not in ids:
            errors.append(f"{name}: unknown parent {concept['parent']}")
        if concept.get("term") and concept["term"] not in terms:
            errors.append(f"{name}: unknown term {concept['term']}")
        if concept.get("entity") and concept["entity"] not in entities:
            errors.append(f"{name}: unknown entity {concept['entity']}")
        if "open_question" in concept and concept["open_question"] not in questions:
            errors.append(f"{name}: unknown open question")
    for group in concepts["disjoint"]:
        errors += [f"disjoint: unknown concept {c}" for c in group if c not in ids]
    for item in concepts["properties"]:
        for end in ("domain", "range"):
            if item[end] not in ids:
                errors.append(f"{item['id']}: unknown {end} {item[end]}")
    for rule in concepts["rules"]:
        if rule["concept"] not in ids or rule["property"] not in properties:
            errors.append(f"rule on {rule['concept']}: unknown concept or property")
        if rule["kind"] not in CARDINALITY:
            errors.append(f"rule on {rule['concept']}: unknown kind {rule['kind']}")
    for term in glossary["terms"]:
        if domain_of(term, concepts) is None:
            errors.append(f"term {term['id']}: no domain")
    return errors


def build_graphs(data):
    """Return three graphs: ontology, glossary (with taxonomy) and mappings."""
    concepts, glossary = data["concepts"], data["glossary"]
    model, contract = data["model"], data["contract"]
    C = Namespace(concepts["namespace"])

    def graph():
        g = Graph()
        for prefix, namespace in (("c", C), ("owl", OWL), ("skos", SKOS)):
            g.bind(prefix, namespace)
        return g

    ontology, skos, mappings = graph(), graph(), graph()

    def term_uri(term_id):
        return C[f"term/{term_id}"]

    def field_uri(name):
        return C[f"field/{name}"]

    def text(value):
        return Literal(value, lang="en")

    # concepts
    for concept in concepts["concepts"]:
        uri = C[concept["id"]]
        ontology.add((uri, RDF.type, OWL.Class))
        ontology.add((uri, RDFS.label, text(concept["label"])))
        if concept.get("parent"):
            ontology.add((uri, RDFS.subClassOf, C[concept["parent"]]))
        if concept.get("exposure"):
            ontology.add((uri, C.countsTowardsExposure, Literal(concept["exposure"])))
            ontology.add((uri, C.basis, text(concept["basis"])))
        if concept.get("open_question"):
            ontology.add((uri, C.openQuestion, Literal(concept["open_question"])))
        if concept.get("term"):
            mappings.add((uri, C.definedByTerm, term_uri(concept["term"])))
        if concept.get("entity"):
            mappings.add((uri, C.mapsToEntity, C[f"entity/{concept['entity']}"]))

    for number, group in enumerate(concepts["disjoint"]):
        node = BNode(f"disjoint{number}")
        head = BNode(f"disjoint{number}members")
        Collection(ontology, head, [C[c] for c in group])
        ontology.add((node, RDF.type, OWL.AllDisjointClasses))
        ontology.add((node, OWL.members, head))

    ranges = {}
    for item in concepts["properties"]:
        uri = C[item["id"]]
        ranges[item["id"]] = C[item["range"]]
        ontology.add((uri, RDF.type, OWL.ObjectProperty))
        ontology.add((uri, RDFS.label, text(item["label"])))
        ontology.add((uri, RDFS.domain, C[item["domain"]]))
        ontology.add((uri, RDFS.range, C[item["range"]]))
        if item.get("open_question"):
            ontology.add((uri, C.openQuestion, Literal(item["open_question"])))

    for number, rule in enumerate(concepts["rules"]):
        node = BNode(f"rule{number:02d}")
        ontology.add((C[rule["concept"]], RDFS.subClassOf, node))
        ontology.add((node, RDF.type, OWL.Restriction))
        ontology.add((node, OWL.onProperty, C[rule["property"]]))
        ontology.add((node, OWL.onClass, ranges[rule["property"]]))
        ontology.add((node, CARDINALITY[rule["kind"]],
                      Literal(rule["count"], datatype=XSD.nonNegativeInteger)))
        ontology.add((node, RDFS.comment, text(rule["meaning"])))

    # taxonomy and glossary
    scheme, taxonomy = C.glossary, C.domains
    for uri, label in ((scheme, "Customer glossary"), (taxonomy, "Data domains")):
        skos.add((uri, RDF.type, SKOS.ConceptScheme))
        skos.add((uri, RDFS.label, text(label)))
    for domain in concepts["domains"]:
        uri = C[f"domain/{domain['id']}"]
        skos.add((uri, RDF.type, SKOS.Concept))
        skos.add((uri, SKOS.inScheme, taxonomy))
        skos.add((uri, SKOS.prefLabel, text(domain["label"])))
        skos.add((uri, C.bianAnchor, Literal(domain["bian"])))
        skos.add((uri, C.bianFit, Literal(domain["fit"])))
    for term in glossary["terms"]:
        uri = term_uri(term["id"])
        skos.add((uri, RDF.type, SKOS.Concept))
        skos.add((uri, SKOS.inScheme, scheme))
        skos.add((uri, SKOS.prefLabel, text(term["name"])))
        skos.add((uri, SKOS.definition, text(term["definition"])))
        skos.add((uri, C.ownerRole, Literal(term["owner"])))
        skos.add((uri, C.status, Literal(term["status"])))
        skos.add((uri, C.inDomain, C[f"domain/{domain_of(term, concepts)}"]))
        if term.get("cde"):
            skos.add((uri, SKOS.notation, Literal(term["cde"])))
        if term.get("open_question"):
            skos.add((uri, C.openQuestion, Literal(term["open_question"])))
        for relation in term.get("related", []):
            link = SKOS.broader if relation["type"] == "is_a" else SKOS.related
            skos.add((uri, link, term_uri(relation["term"])))
        for name in term.get("fields", []):
            mappings.add((uri, C.field, field_uri(name)))

    # model fields, with sensitivity and quality rules from the contract
    contract_fields = {
        f"{table['name']}.{field['name']}": field
        for table in contract["schema"]
        for field in table["properties"]
    }
    for entity in model["entities"]:
        for attribute in entity["attributes"]:
            name = f"{entity['name']}.{attribute['name']}"
            uri = field_uri(name)
            mappings.add((uri, RDF.type, C.Field))
            mappings.add((uri, RDFS.label, Literal(name)))
            mappings.add((uri, C.inEntity, C[f"entity/{entity['name']}"]))
            published = contract_fields.get(name)
            if published:
                mappings.add((uri, C.sensitivity, Literal(published["classification"])))
                for rule in published.get("quality", []):
                    mappings.add((uri, C.qualityRule, Literal(rule["id"])))
    for item in model["open_questions"]:
        uri = C[f"question/{item['id']}"]
        mappings.add((uri, C.number, Literal(item["id"])))
        mappings.add((uri, RDFS.label, text(item["question"])))
        mappings.add((uri, C.ownerRole, Literal(item["owner"])))
    return ontology, skos, mappings


PREFIXES = """
PREFIX c: <{namespace}>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
"""

def impact_query(term_id):
    """What a change to one term touches. Links only, not data lineage."""
    counted = ""
    if term_id == "exposure":
        # only the exposure definition reaches the holdings counted in it
        counted = """
          UNION
          { ?k c:countsTowardsExposure "yes" ; c:definedByTerm ?t .
            ?t c:field ?f . ?f rdfs:label ?item .
            BIND("Field of a counted holding (to check)" AS ?kind) }"""
    return """
        SELECT DISTINCT ?kind ?item WHERE {
          BIND(<{namespace}term/%s> AS ?term)
          { ?term c:field ?f . ?f rdfs:label ?item . BIND("Field" AS ?kind) }
          UNION
          { ?term c:field ?f . ?f c:qualityRule ?item .
            BIND("Quality rule" AS ?kind) }
          UNION
          { ?term c:openQuestion ?q . ?t c:openQuestion ?q ;
              skos:prefLabel ?item . FILTER(?t != ?term)
            BIND("Term waiting on the same question" AS ?kind) }
          UNION
          { ?term c:openQuestion ?q . ?t c:openQuestion ?q ; c:field ?f .
            FILTER(?t != ?term) ?f rdfs:label ?item .
            BIND("Field of a waiting term" AS ?kind) }%s
          UNION
          { ?term c:openQuestion ?q . ?k c:openQuestion ?q ;
              a owl:Class ; rdfs:label ?item . BIND("Concept" AS ?kind)
            FILTER NOT EXISTS { ?k c:definedByTerm ?term } }
        } ORDER BY ?kind ?item""" % (term_id, counted)


QUERIES = {
    "classified": """
        SELECT ?field ?class WHERE {
          ?f rdfs:label ?field ; c:sensitivity ?class .
          FILTER(?class NOT IN ("INTERNAL", "PUBLIC"))
        } ORDER BY DESC(?class) ?field""",
    "unclassified_copies": """
        SELECT DISTINCT ?field ?term ?class WHERE {
          ?t c:field ?f, ?g ; skos:prefLabel ?term .
          ?g c:sensitivity ?class .
          ?f rdfs:label ?field .
          FILTER NOT EXISTS { ?f c:sensitivity ?any }
          FILTER(?class NOT IN ("INTERNAL", "PUBLIC"))
        } ORDER BY DESC(?class) ?field""",
    "exposure": """
        SELECT ?holding ?counts ?basis WHERE {
          ?k rdfs:subClassOf+ c:Holding ; rdfs:label ?holding ;
             c:countsTowardsExposure ?counts ; c:basis ?basis .
        } ORDER BY DESC(?counts) ?holding""",
    "impact": impact_query("exposure"),
    "person": """
        SELECT ?from ?relation ?to ?question ?who WHERE {
          ?first rdfs:domain c:PersonalLoan ; rdfs:range ?middle .
          ?second rdfs:domain ?middle ; rdfs:range c:CommercialClient .
          VALUES ?step { 1 2 }
          BIND(IF(?step = 1, ?first, ?second) AS ?p)
          ?p rdfs:label ?relation ; rdfs:domain/rdfs:label ?from ;
             rdfs:range/rdfs:label ?to .
          OPTIONAL { ?p c:openQuestion ?n . ?q c:number ?n ; rdfs:label ?question ;
                     c:ownerRole ?who . }
        } ORDER BY ?step""",
}


def run_query(graph, namespace, query):
    text = PREFIXES.format(namespace=namespace) + query.replace(
        "{namespace}", namespace
    )
    return [[None if v is None else str(v) for v in row] for row in graph.query(text)]


def answer(graph, namespace):
    """Run every query. Returns {name: list of rows of plain values}."""
    return {
        name: run_query(graph, namespace, query) for name, query in QUERIES.items()
    }


def sections(results):
    """The four questions, each as (title, short answer, [(headers, rows)])."""
    classified = results["classified"]
    copies = results["unclassified_copies"]
    counts = {value: [r[0] for r in results["exposure"] if r[1] == value]
              for value in ("yes", "no", "undecided")}
    person = results["person"]
    open_step = next((r for r in person if r[3]), None)

    def names(items):
        return ", ".join(items) or "none"

    return [
        (
            "Which fields hold confidential or restricted client data?",
            f"{len(classified)} fields in the contract are classified above"
            f" internal. But {len(copies)} fields in tables the contract does not"
            " publish carry the same business term as one of them, and have no"
            " classification.",
            [
                (["Classified field", "Class"], classified),
                (["Unclassified field", "Same term as", "Classified elsewhere as"],
                 copies),
            ],
        ),
        (
            "Which holdings count towards a client's exposure?",
            f"Counted: {names(counts['yes'])}. Not counted: {names(counts['no'])}."
            f" Not decided: {names(counts['undecided'])}.",
            [(["Holding", "Counts", "Why"], results["exposure"])],
        ),
        (
            "What is affected if the definition of exposure changes?",
            f"{len(results['impact'])} fields, rules, terms and concepts to look"
            " at. These follow links between terms, fields and open questions;"
            " the model holds no field-level lineage.",
            [(["Kind", "Item"], results["impact"])],
        ),
        (
            "What connects a person's loan to a company?",
            (" then ".join(f"{r[0]} {r[1]} {r[2]}" for r in person) + "."
             + (f" The last step is not settled: {open_step[3]}"
                f" ({open_step[4]})" if open_step else "")),
            [(["From", "Relation", "To"], [r[:3] for r in person])],
        ),
    ]


def diagram(concepts):
    """The concepts as an SVG drawing, laid out from their positions."""
    width, height = 200, 56
    boxes = {c["id"]: c for c in concepts["concepts"]}

    def at(name, dx, dy):
        x, y = boxes[name]["position"]
        return f"{x + dx},{y + dy}"

    out = [
        '<svg viewBox="0 0 960 600" role="img" aria-label="Customer concepts">',
        '<defs><marker id="open" viewBox="0 0 12 12" refX="11" refY="6"'
        ' markerWidth="12" markerHeight="12" orient="auto">'
        '<path d="M1 1L11 6L1 11z" class="hollow"/></marker>'
        '<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5"'
        ' markerWidth="7" markerHeight="7" orient="auto">'
        '<path d="M0 0L10 5L0 10z" class="solid"/></marker></defs>',
    ]

    def line(points, marker):
        out.append(f'<polyline points="{points}" marker-end="url(#{marker})"/>')

    # "is a kind of"
    for name, box in boxes.items():
        parent = box.get("parent")
        if parent:
            px, py = boxes[parent]["position"]
            x, y = box["position"]
            bend = py + height + 32
            line(f"{x + 100},{y} {x + 100},{bend} {px + 100},{bend}"
                 f" {px + 100},{py + height}", "open")
    # relations
    routes = {
        "describes": (at("SourceClientRecord", 100, 0),
                      at("CommercialClient", 100, height), (498, 112)),
        "recordedUnder": (at("Holding", 100, 0),
                          at("SourceClientRecord", 100, height), (498, 232)),
        "linkedTo": (at("Person", 0, 28),
                     at("CommercialClient", width, 28), (624, 40)),
        "owedBy": (at("Exposure", width, 28),
                   at("CommercialClient", 0, 28), (296, 40)),
        "arisesFrom": (f"{at('Exposure', 100, height)} {at('Exposure', 100, 268)}",
                       at("Holding", 0, 28), (176, 280)),
        "borrowedBy": (f"{at('PersonalLoan', 100, height)} 370,585 945,585 945,48",
                       at("Person", width, 28), (760, 577)),
    }
    for item in concepts["properties"]:
        if item["id"] in routes:
            start, end, (x, y) = routes[item["id"]]
            line(f"{start} {end}", "arrow")
            out.append(f'<text x="{x}" y="{y}" class="rel">'
                       f'{html.escape(item["label"])}</text>')
    for name, box in boxes.items():
        x, y = box["position"]
        state = "open" if box.get("open_question") else "box"
        out.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}"'
                   f' rx="8" class="{state}"/>')
        out.append(f'<text x="{x + 100}" y="{y + 34}" class="name">'
                   f'{html.escape(box["label"])}</text>')
    out.append("</svg>")
    return "\n".join(out)


STYLE = """
:root { color-scheme: light dark; --line: #8886; --ink: #222; --bg: #fff; --open: #f59e0b; }
@media (prefers-color-scheme: dark) { :root { --ink: #eee; --bg: #121212; } }
body { font: 15px/1.5 system-ui, sans-serif; max-width: 1000px; margin: 0 auto; padding: 24px; color: var(--ink); background: var(--bg); }
.note { background: #f59e0b26; padding: 8px 12px; border-radius: 6px; }
svg { width: 100%; height: auto; margin: 12px 0; }
polyline { fill: none; stroke: var(--ink); stroke-width: 1.2; opacity: .7; }
.hollow { fill: var(--bg); stroke: var(--ink); } .solid { fill: var(--ink); }
rect.box { fill: #2563eb1f; stroke: #2563eb; } rect.open { fill: #f59e0b26; stroke: var(--open); stroke-width: 2; }
text { fill: var(--ink); } .name { text-anchor: middle; font-weight: 600; font-size: 15px; } .rel { font-size: 13px; }
table { border-collapse: collapse; width: 100%; margin: 8px 0 16px; }
th, td { border: 1px solid var(--line); padding: 4px 10px; text-align: left; vertical-align: top; }
.answer { font-size: 17px; }
"""


def page(data, results):
    concepts = data["concepts"]
    out = [
        "<!doctype html>", '<html lang="en"><head><meta charset="utf-8">',
        "<title>Customer ontology: thin slice</title>",
        f"<style>{STYLE}</style></head><body>",
        "<h1>Customer ontology: thin slice</h1>",
        '<p class="note">Draft. Concepts and definitions are proposals that no'
        " owner has approved. The rules are statements; nothing checks data"
        " against them.</p>",
        diagram(concepts),
        "<p>A hollow arrowhead means “is a kind of”. An amber box waits on an"
        " open question.</p>",
        "<h2>Rules</h2>",
        "<table><tr><th>Rule, as proposed</th></tr>" + "".join(
            f"<tr><td>{html.escape(rule['meaning'])}</td></tr>"
            for rule in concepts["rules"]) + "</table>",
    ]
    for number, (title, summary, tables) in enumerate(sections(results), 1):
        out.append(f"<h2>{number}. {html.escape(title)}</h2>")
        out.append(f'<p class="answer">{html.escape(summary)}</p>')
        for headers, rows in tables:
            out.append("<table><tr>" + "".join(
                f"<th>{html.escape(h)}</th>" for h in headers) + "</tr>")
            for row in rows:
                out.append("<tr>" + "".join(
                    f"<td>{html.escape(v or '')}</td>" for v in row) + "</tr>")
            out.append("</table>")
    out.append("</body></html>")
    return "\n".join(out) + "\n"


def outputs(data):
    """Return ({file name: content}, query results)."""
    ontology, skos, mappings = build_graphs(data)
    combined = ontology + skos + mappings
    results = answer(combined, data["concepts"]["namespace"])
    files = {
        "customer-ontology.ttl": ontology.serialize(format="turtle"),
        "customer-glossary.ttl": skos.serialize(format="turtle"),
        "customer-mappings.ttl": mappings.serialize(format="turtle"),
        "answers.html": page(data, results),
    }
    return files, results


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the ontology thin slice.")
    parser.add_argument("--check", action="store_true",
                        help="fail if generated files are out of date")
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

    for number, (title, summary, _tables) in enumerate(sections(results), 1):
        print(f"{number}. {title}\n   {summary}")
    if stale:
        print("Out of date: " + ", ".join(stale))
        return 1
    print(f"Files {'are current' if args.check else 'written'} in {OUT.name}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
