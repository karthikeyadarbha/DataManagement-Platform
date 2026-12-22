# Ontology thin slice: Customer product

**Draft.** No owner has approved the concepts or definitions.

A small ontology for the Customer product: 10 concepts, the relations between them and 8 proposed rules, linked to the glossary, the information model and the data contract. It answers four test questions.

## See the answers

Open [generated/answers.html](generated/answers.html) in a browser. It needs no server and no network.

## What it is made from

| File | Holds |
| --- | --- |
| `customer.concepts.yaml` | Concepts, relations, rules and data domains. The only new thing to maintain. |
| `../model/customer.glossary.yaml` | Terms and definitions |
| `../model/customer.model.yaml` | Entities, fields and open questions |
| `../contract/customer.odcs.yaml` | Field classification and quality rule IDs |

| Generated file | Format |
| --- | --- |
| `generated/customer-ontology.ttl` | Concepts, relations and rules in OWL |
| `generated/customer-glossary.ttl` | Glossary and domain taxonomy in SKOS |
| `generated/customer-mappings.ttl` | Links from terms and concepts to fields, classification and open questions |
| `generated/answers.html` | The diagram, the rules and the four answers |

The four questions are SPARQL queries in `build_ontology.py`.

## Rebuild

From this folder:

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python build_ontology.py
.venv/bin/python -m unittest discover -s tests
```

`build_ontology.py --check` fails if a generated file is out of date.

## The governance metadata layer

The ontology above describes the business. A second set describes the metadata about it, as four separate ontology graphs, one for each area, drawn from the DAMA-DMBOK knowledge areas:

| Area | Holds |
| --- | --- |
| `ownership` | Data products, published fields, owner roles, classification tags, rules, and the clauses and documents the rules come from |
| `metadata` | Business metadata (terms, critical data elements, domains, business lines), technical metadata (tables, field types, the data contract) and operational metadata (service levels, load runs, approval decisions) |
| `lineage` | Systems, data flows, column mappings, source columns, downstream consumers |
| `quality` | The six quality dimensions, checks, incidents, policy exceptions |

Each area is written as `generated/<area>-ontology.ttl` (its concepts, relations and restrictions), `generated/<area>-graph.ttl` (what the platform holds today) and `generated/<area>.html` (a picture and the questions the graph answers). Open [generated/governance.html](generated/governance.html) for the list. The graphs share one set of names, so a field in the lineage graph is the same field in the metadata graph, and loading them together answers questions that cross areas.

One source file, `governance.concepts.yaml`, holds the vocabulary: 26 concepts, 39 relations and 30 restrictions, each tagged with the areas it belongs to. Each restriction names the draft rules (B239-xx, STD-xx, SOP-xx) that say the same. `build_governance.py` also reads the contract, glossary, owners file, source register (`../assessment/sources.yaml`), the domains in `customer.concepts.yaml` and both rule registers.

The graph holds what the platform holds today, so a question is a query. Examples: 21 published fields have no business term (B239-03 and STD-12 ask for none), 28 are fed by no column mapping (STD-07 and STD-11 ask for complete lineage), and the contract measures "conformity", which is not one of the six dimensions in the procedure. A dashed box is a concept with nothing recorded: quality incidents, policy exceptions and downstream consumers. The lineage page also shows which draft rules cover each part of the lineage area, and which parts the documents give no rule for.

**Quality at attribute level.** A rule in `../rules/*.rules.yaml` with a `quality:` block (dimension, optional severity, and a scope) becomes one *quality expectation* for each attribute its scope reaches. A scope is a list of fields, "every register CDE", "every required field", a field-name suffix, or "the whole product" (a gate, not counted against attributes). Each expectation is linked to the rule that states it and to the checks that test it: a check counts only if it is on that attribute (or a program check implements the rule); a check on the whole table is shown but does not count as testing an attribute. [generated/quality-matrix.html](generated/quality-matrix.html) shows every attribute against the six dimensions, and each card of the trace page lists what is expected of that field. The strategy is in [../rules/quality-strategy.md](../rules/quality-strategy.md).

```sh
.venv/bin/python build_governance.py          # write
.venv/bin/python build_governance.py --check  # fail if out of date
```

What it does not do:

- **The DAMA mapping is a reading.** The knowledge area on each concept is the drafter's; no DAMA text is in the repository.
- **Lineage is the source register only.** Flows added in the portal are stored there, not in `sources.yaml`, so they are not in this graph.
- **Business lines are proposed.** Which domain serves Commercial or Private Banking is a guess from the standard, in `domain_lines`; no one has confirmed it.
- **Not connected to the portal.** The restrictions are statements nobody has approved, and nothing checks them. The rules in the portal do the checking.

## What it does not do

- **No reasoner runs.** The rules are written in OWL but nothing tests them for consistency or infers anything from them.
- **No data is checked.** A rule such as "a commercial loan sits under one client record" is a statement. The quality rules in the contract and spike do the checking.
- **No lineage.** "What is affected by a change" follows links between terms, fields and open questions, so it is a list to check, not a complete impact analysis.
- **Not connected to the portal.** Approvals there do not change these files. The status shown is the status in the YAML.

## Is it worth keeping?

Not proven yet. The four answers come from the links between glossary, model and contract; none of them needs OWL, and a script over the YAML files could produce the same lists. What the ontology adds today:

- a standard format (OWL, SKOS) that a catalog tool could import, though no import has been tried;
- the kinds of holding, and whether each counts towards exposure, written down in one place;
- one graph that can be queried across all four sources.

Decide at the Stage 3 review whether a real use case needs reasoning. Until then, keep the slice this small.
