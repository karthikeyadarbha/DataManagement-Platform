# Customer product: information model

Draft 1 · 18 December 2026 · Proposed, for review by the product squad and data owners. Not frozen.

Covers tasks IM-1 to IM-4 (document 05). Document 01 gives the information model to the product squads, with our review. This draft gives them something to correct. It is not the bank's data dictionary, which we do not have.

## In plain words

The model says what things the Customer product keeps, how they connect and what identifies each one. The central idea has three levels:

1. **Golden client:** the one real-world company.
2. **Source client record:** how one system knows that company, under its own local number.
3. **Holding:** a loan, account or trade that sits under a source client record.

Matching joins level 2 to level 1. Money lives at level 3. Totals are built by adding holdings up through both links.

## Three decisions to take first

| # | Problem found while modelling | Proposal |
| --- | --- | --- |
| 1 | **The matching passes may have nothing to compare.** Passes 1 and 3 use LEI and registration number. The documents place these only in the reference extract. Pass 4 uses postcode, which no document lists as a source field. | Source owners confirm which identifiers each system holds (IM-1) before the passes are built |
| 2 | **Trade can miss the steward queue target.** A trade record with no identifier can only reach pass 4, and a name match there goes to the steward queue. The test plan allows 5% of candidates or fewer. | Find an identifier that trade shares with another system, or agree a separate rule or target for trade |
| 3 | **A rebuild could lose golden IDs and steward decisions.** Document 04 says the database can be rebuilt from landing files and Git. Neither holds the IDs already issued or what stewards decided. | Treat the ID register and match decisions as records to keep, not as tables to rebuild |

## The model

```mermaid
erDiagram
    GOLDEN_CLIENT ||--o{ CLIENT_CROSSWALK : "is known as"
    SOURCE_CLIENT ||--o{ CLIENT_CROSSWALK : "maps through"
    SOURCE_CLIENT ||--o{ MATCH_DECISION : "is compared in"
    SOURCE_CLIENT ||--o{ HOLDING : "holds"
    PERSON ||--o{ HOLDING : "borrows personal loan"
    PERSON ||--o{ PERSON_CLIENT_LINK : "is linked by"
    GOLDEN_CLIENT ||--o{ PERSON_CLIENT_LINK : "has"
    GOLDEN_CLIENT ||--o{ EXPOSURE_LINE : "owes"
    HOLDING ||--o{ EXPOSURE_LINE : "is published as"
    GOLDEN_CLIENT ||--o{ CLIENT_360 : "is summarised in"

    GOLDEN_CLIENT {
        text golden_id PK
        text status
        text surviving_golden_id FK
    }
    SOURCE_CLIENT {
        text source PK
        text local_client_id PK
        text name
        text country
    }
    CLIENT_CROSSWALK {
        text source PK
        text local_client_id PK
        timestamp valid_from PK
        text golden_id FK
    }
    MATCH_DECISION {
        text decision_id PK
        text decision
        text rule_used
        text decided_by
    }
    HOLDING {
        text source PK
        text holding_id PK
        text local_client_id FK
        text product_type
        text currency
        date as_of_date
    }
    PERSON {
        text person_id PK
    }
    PERSON_CLIENT_LINK {
        text person_id PK
        text golden_id PK
        text relationship
    }
    EXPOSURE_LINE {
        text load_id PK
        text source PK
        text holding_id PK
        text golden_id FK
    }
    CLIENT_360 {
        text load_id PK
        text golden_id PK
        text currency PK
        bigint exposure_total
        bigint deposit_total
    }
```

In the diagram, a personal loan belongs to a person. Whether it also sits under a source client record depends on how the lending system records it (IM-4).

## Entities

| Entity | One row per | Key | History |
| --- | --- | --- | --- |
| `source_client` | Client record in one source, as received | source + local client number | Every load kept |
| `golden_client` | Real-world company | golden_id | Merged and closed rows stay |
| `client_crosswalk` | Source client record and the period it mapped to a golden ID | source + local client number + valid_from | Closed rows stay |
| `match_decision` | Pair of source client records the rules compared | decision_id | Nothing deleted |
| `holding` | Loan, account, trade or guarantee | source + holding ID | Every load kept |
| `person` | Individual who borrows a personal loan | person_id | Every load kept |
| `person_client_link` | Person and company they are linked to | person_id + golden_id | Closed rows stay |
| `exposure_line` | Exposure-bearing holding in one load | load_id + source + holding ID | Every load kept |
| `client_360` | Client and currency in one load | load_id + golden_id + currency | Every load kept |

### Golden ID

- Issued once, from a register. It is never worked out from sort order or from an attribute such as Tax ID.
- It stays the same through reloads and attribute changes.
- On a merge, one ID survives and the others point to it. On a reversal, the split-off client gets a new ID (document 02).

### Exposure lines and totals

`client_360` adds up `exposure_line`. Each line keeps its source, holding and product type, so a figure traces to the holdings behind it and personal loans stay marked (decision D17).

A line whose owner is not yet known keeps an empty golden_id. It stays out of `client_360` and is counted as unmatched, so that attributed plus unmatched equals the source total. Document 02 requires `client_360` exposure to equal the source total. The owner of that rule must say whether unmatched lines block the load.

## Source field lists (IM-1 and IM-2)

### Client record fields

"Documented" means documents 02 or 04 say or imply the source holds it. "Confirm" means they are silent.

| Field | Reference | Lending | Deposits | Trade | Used by |
| --- | --- | --- | --- | --- | --- |
| local_client_id | Confirm | Documented | Documented | Documented | Crosswalk key |
| name | Documented | Documented | Documented | Documented | Passes 3 and 4 |
| country | Documented | Documented | Documented | Documented | Passes 2, 3 and 4 |
| postcode | Confirm | Confirm | Confirm | Confirm | Pass 4 |
| tax_id | Confirm | Documented | Documented | Often missing | Pass 2 |
| lei | Documented | Confirm | Confirm | Confirm | Pass 1 |
| registration_number | Documented | Confirm | Confirm | Confirm | Pass 3 |

Any identifier may be blank in any source. The local client number and name may not.

### Holding fields

All of these are proposals. IDs starting CDE- are in the division register; those starting CUS-CDE- are specific to this product.

| Field | Lending | Deposits | Trade | Critical element |
| --- | --- | --- | --- | --- |
| holding_id | Loan or facility number | Account number | Trade or guarantee number | |
| local_client_id | Yes | Yes | Yes | |
| product_type | commercial or personal | current or term | trade or guarantee | |
| currency | Yes | Yes | Yes | CUS-CDE-16 (lending) |
| outstanding balance | Yes | | | CDE-014 |
| credit limit | Yes | | | CUS-CDE-13 |
| balance | | Yes | | CUS-CDE-18 |
| trade exposure | | | Yes | CUS-CDE-20 |
| as_of_date | Yes | Yes | Yes | CUS-CDE-17, CUS-CDE-19 |
| days past due, risk grade | Yes | | | CUS-CDE-14, CDE-016 |
| person_id | Personal loans only | | | |

Amounts are whole numbers in minor units (cents or pence), in their own currency.

## Person link for personal loans (IM-4)

A personal loan is borrowed by a person, not by the company. The model therefore keeps the person and the link to the company apart.

The trial assumes the loan carries the company's Tax ID. Treat that as a stand-in for test data only. The data owners need to answer:

1. What identifies the person in the lending system?
2. What records that the person is connected to the company: owner, director, guarantor or something else?
3. If one person is linked to two companies, which one does the loan count under? Counting it under both overstates total exposure.

## What this changes in work already drafted

**Contract draft (`prototype/contract/customer.odcs.yaml`)**

- `golden_client` needs a way to keep earlier values of a row. This draft does not yet settle how.
- `exposure_line` is not in the contract. Whether it is published or internal is a decision.

**Spike (`prototype/spike/`)**

It has no local client numbers, so each loan, account and trade is matched as if it were a client record. Its golden IDs are numbered in Tax ID order, so they can change between loads. It is throwaway, so we change the next build, not the spike.

## Open decisions

| # | Question | Who decides (role, proposed) |
| --- | --- | --- |
| 1 | Which identifiers does each source hold? | Source system owners |
| 2 | How are trade records linked to clients? | Head of trade finance |
| 3 | Where are golden IDs and steward decisions kept so a rebuild does not lose them? | Data management lead |
| 4 | How is a person linked to a company, and what if there are two? | Head of commercial lending |
| 5 | Does exposure mean outstanding balance, limit or net of provisions, and does it include trade? | Head of commercial lending, with the trade owner (SM-6) |
| 6 | Do unmatched exposure lines block the load? | Owner of the reconciliation rule |
| 7 | Is `exposure_line` part of the published product? | Product squad, with our review |
| 8 | Is country and status INTERNAL (document 02) or CONFIDENTIAL-COMM (document 03)? | Data management lead (SM-3) |
