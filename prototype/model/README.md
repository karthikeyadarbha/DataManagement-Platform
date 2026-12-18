# Customer information model

[customer.model.yaml](customer.model.yaml) holds the model's structure: entities, keys, attributes, relationships, which source holds which field, and the open questions. **Change the model there.** [model.md](model.md) is generated from it.

It is a draft. Nothing in it is approved.

## Run it

It uses the contract's Python environment (see [the contract README](../contract/README.md)). From the repository root:

```sh
prototype/contract/.venv/bin/python prototype/model/model_tool.py          # check
prototype/contract/.venv/bin/python prototype/model/model_tool.py --write  # redraw model.md
prototype/contract/.venv/bin/python -m unittest discover -s prototype/model/tests
```

The check fails if the model refers to something that does not exist, if `model.md` is out of date, or if the data contract's tables, fields, keys or critical element tags differ from the model.

## What lives where

| Content | Place |
| --- | --- |
| Structure | `customer.model.yaml` |
| Definitions, sensitivity, quality rule IDs | `../contract/customer.odcs.yaml` |
| Reasoning and discussion | [docs/06-customer-information-model.md](../../docs/06-customer-information-model.md) and its Claude Doc |

The diagram in the Claude Doc is drawn by hand and is **not** updated from this file.

## Not built

There is no ontology, and nothing loads this file into a catalog or runs the check on commit.
