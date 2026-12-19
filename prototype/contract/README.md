# Customer product data contract (draft)

[customer.odcs.yaml](customer.odcs.yaml) is the Customer product's written promise: its tables, fields, meanings, sensitivity, owner, freshness and the IDs of its quality rules. It follows the Open Data Contract Standard (ODCS) 3.2.0.

**It is a draft.** The field lists are proposals, and no owner is named yet.

## Check it

From the repository root:

```sh
python3 -m venv prototype/contract/.venv
prototype/contract/.venv/bin/pip install -r prototype/contract/requirements.txt
prototype/contract/.venv/bin/python prototype/contract/validate_contract.py
```

The check fails if the file breaks the ODCS schema, or if any of these is true:

- there is no owner or no freshness promise;
- a field has no definition, type or sensitivity class;
- a quality rule carries its own text or threshold (those belong in the approval workflow);
- a critical data element (CDE-001 to CDE-025 in the division register, or a product-only CUS-CDE-nn) is neither on a field nor listed with a reason for leaving it out;
- a field's classification differs from what the register gives its element.

Run the tests with `prototype/contract/.venv/bin/python -m unittest discover -s prototype/contract/tests`.

## Quality rule IDs (proposed)

| ID | Rule in document 02 |
| --- | --- |
| CUS-CMP-01 | Completeness: Tax ID present |
| CUS-VAL-01 | Validity: Tax ID format and country code |
| CUS-UNQ-01 | Uniqueness: one active client per country and Tax ID |
| CUS-CON-01 | Consistency: same country in every source |
| CUS-REC-01 | Reconciliation: exposure equals the source total |
| CUS-TIM-01 | Timeliness: files land on time |

## To confirm

- **Sensitivity.** Document 02 marks country and status as Internal; document 03 marks them Confidential. This draft uses Confidential, the stricter of the two.
- **Personal exposure.** `personal_exposure_total` is our way of marking personal loans (decision D17).
- **Definitions.** Exposure and deposit balance are not yet defined (SM-6 and the deposits owner).

## Not built yet

The spike's tables do not match this contract. It has no `match_decision` table, history, status or load IDs. Nothing checks the database against the contract, and nothing runs this check on commit.

The schema file in `schema/` is the official one from the [ODCS repository](https://github.com/bitol-io/open-data-contract-standard), tag v3.2.0, unchanged (Apache 2.0 licence).
