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

## Critical data element IDs

The glossary and contract follow the division register (CPB-DG-ART-003, version 1.1, a draft) for names, definitions, owners, IDs and classification. `CDE-nnn` is a register element. `CUS-CDE-nn` is critical to this product and not in the register.

Design documents 03 and 06 use these IDs. For older material, this is how the old numbers map:

| Was | Now | Was | Now |
| --- | --- | --- | --- |
| CDE-01 golden ID | CDE-001 | CDE-10 parent client | CDE-005 |
| CDE-02 legal name | CDE-003 | CDE-11 relationship manager | CDE-011 |
| CDE-03 tax ID | CDE-004 | CDE-12 loan balance | CDE-014 |
| CDE-06 LEI | CDE-002 | CDE-15 risk grade | CDE-016 |
| CDE-08 industry | CDE-008 | All others | `CUS-` and the old number |

Three of ours are close to a register element but not the same, so both are listed: credit limit and CDE-013 (per client, not per group), deposit balance and CDE-020 (all accounts, not only current), trade exposure and CDE-022 (includes guarantees, not only letters of credit).

