# Customer information model and glossary

[customer.model.yaml](customer.model.yaml) holds the model's structure: entities, keys, attributes, relationships, which source holds which field, and the open questions. **Change the model there.** [model.md](model.md) is generated from it.

[customer.glossary.yaml](customer.glossary.yaml) holds the business terms: each with a definition, owner role, status, critical data element and the model fields it describes. [glossary.md](glossary.md) is generated from it.

Both are drafts. Nothing in them is approved.

## Run it

It uses the contract's Python environment (see [the contract README](../contract/README.md)). From the repository root:

```sh
prototype/contract/.venv/bin/python prototype/model/model_tool.py          # check
prototype/contract/.venv/bin/python prototype/model/model_tool.py --write  # regenerate the pages
prototype/contract/.venv/bin/python -m unittest discover -s prototype/model/tests
```

The check fails if the model or glossary refers to something that does not exist, a critical data element has no term, a generated page is out of date, or the data contract's tables, fields, keys or critical element tags differ from the model. It also lists tags still to settle, without failing.

To approve a term, set `status: approved` and add a `history` entry with the date, approver and decision. This is a plain file edit and is not authenticated.

## What lives where

| Content | Place |
| --- | --- |
| Structure | `customer.model.yaml` |
| Business terms and their definitions | `customer.glossary.yaml` |
| Field descriptions, sensitivity, quality rule IDs | `../contract/customer.odcs.yaml` |
| Reasoning and discussion | [docs/06-customer-information-model.md](../../docs/06-customer-information-model.md) and its Claude Doc |

The diagram in the Claude Doc is drawn by hand and is **not** updated from this file.

## Not built

There is no ontology, and nothing loads this file into a catalog or runs the check on commit.
