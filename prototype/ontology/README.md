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
