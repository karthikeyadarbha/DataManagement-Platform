# Data quality strategy: attribute level

**Draft.** Written from the supplied documents (STD-001, SOP-002, ART-003, BCBS 239). Nothing here is approved. The rules it refers to are drafts in the portal, owned by the Data Management Lead on a proposed basis.

## What changed

Quality used to be stated per table (the contract has one table-level check per dimension) and per rule. It is now stated for every attribute of every table, the way lineage is: a rule says which attributes it reaches, and the platform shows what each attribute is expected to meet and whether anything tests it.

## Three layers

| Layer | What it covers | Source | Counts against attributes? |
|---|---|---|---|
| Product gate | The product as a whole before release (GATE-06, ART-02) | ART-003 section 3 | No |
| Table | A check on the table (completeness of a load, freshness of the table) | Contract `quality:` blocks | No: it is shown, not counted as testing an attribute |
| Attribute | One dimension asked of one attribute | Rules with a `quality:` block | Yes |

## Six dimensions

Completeness, accuracy, timeliness, consistency, validity, uniqueness (SOP-002 section 3, the Trust Score formula). The contract's "conformity" is read as validity; that reading is a proposal (`dimension_aliases` in `governance.concepts.yaml`) and needs a person's decision.

## Where each expectation comes from

| Rule | Dimension | Reaches | Severity |
|---|---|---|---|
| ART-01 | Completeness | Register CDEs that are required | BLOCKER |
| ART-03 | Validity | Every attribute that carries a CDE id | not stated |
| ART-04 | Validity | LEI (CDE-002) | not stated |
| ART-05 | Uniqueness | Golden party ID (CDE-001) | not stated |
| ART-06 | Validity | Tax ID (CDE-004) | not stated |
| SOP-21 | Completeness | Every register CDE | P1 |
| SOP-22 | Timeliness | Attributes ending `.load_time` | P2 |
| B239-02, -05 | Accuracy | The fields each rule names | not stated |
| B239-04 | Uniqueness | golden_id | not stated |
| B239-09, -14 | Completeness | The fields each rule names | not stated |
| B239-12 | Timeliness | The fields it names | not stated |

ART-02 (GATE-06) is a product gate. The dimension on the BCBS rules is the drafter's reading; the paragraphs do not name dimensions.

## What coverage means

For each attribute and dimension the matrix gives one of four states: **asked and tested**, **asked, not tested** (the common one today), **tested, not asked** (a contract check no document requires), or neither. "Tested" means a check on that attribute, or a program check that implements the rule. Pass or fail still comes only from a check, never from a model.

## What runs today

`ART-01` and `SOP-21` have checks (`checks/checks.py`): a not-null check at BLOCKER on every required register-CDE attribute, and a null-rate watch that opens a P1 incident when the rate rises by more than 2 percentage points since the last load. Both take their scope and severity from the rule register, so the matrix and the check cannot disagree. They run once the rules are approved; a trial run is marked "does not count". See [../checks/README.md](../checks/README.md).

## What a person must decide

- Whether "conformity" means validity.
- What "spike > 2%" in SOP-21 is measured against. The check reads it as percentage points since the last load, because the rule's own examples only hold that way. Also what T+1 means in SOP-22.
- Severities for the validity, accuracy and uniqueness expectations: the documents state none, so the matrix shows none.
- Whether CDEs specific to the product (CUS-CDE-nn, not in the register) are in scope of ART-01 and SOP-21. Today they are not.
- Who owns each rule: the Data Management Lead is proposed throughout.

## Not done

Validity, accuracy, uniqueness and the other timeliness expectations still have no check. The spike load predates the contract's `lei` column, so SOP-21 cannot be fully tested until it is reloaded.
