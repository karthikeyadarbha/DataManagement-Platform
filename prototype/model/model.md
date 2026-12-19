# Customer information model (generated)

Generated from `customer.model.yaml` by `model_tool.py --write`. Do not edit.

Version 0.2.0, status: draft.

```mermaid
erDiagram
    golden_client ||--o{ client_crosswalk : "belongs to"
    source_client ||--o{ client_crosswalk : "maps"
    source_client ||--o{ match_decision : "pairs"
    source_client ||--o{ holding : "held under"
    person ||--o{ holding : "borrowed by"
    person ||--o{ person_client_link : "links"
    golden_client ||--o{ person_client_link : "links to"
    holding ||--o{ exposure_line : "published from"
    golden_client ||--o{ exposure_line : "owed by"
    golden_client ||--o{ client_360 : "summarises"
    source_client {
        text source PK
        text local_client_id PK
        text name
        text country
        text postcode
        text tax_id
        text lei
        text registration_number
    }
    golden_client {
        text golden_id PK
        text status
        text surviving_golden_id
        text legal_name
        text country
        text tax_id
        text lei
        text registration_number
        text load_id
        timestamp load_time
    }
    client_crosswalk {
        text source PK
        text local_client_id PK
        timestamp valid_from PK
        timestamp valid_to
        text golden_id
        text load_id
        timestamp load_time
    }
    match_decision {
        text decision_id PK
        text left_source
        text left_local_client_id
        text right_source
        text right_local_client_id
        text decision
        text rule_used
        numeric score
        text decided_by
        timestamp decided_at
        text load_id
        timestamp load_time
    }
    holding {
        text source PK
        text holding_id PK
        text local_client_id
        text person_id
        text product_type
        text currency
        bigint outstanding_balance
        bigint credit_limit
        bigint balance
        bigint trade_exposure
        integer days_past_due
        text risk_grade
        date as_of_date
    }
    person {
        text person_id PK
    }
    person_client_link {
        text person_id PK
        text golden_id PK
        text relationship
    }
    exposure_line {
        text load_id PK
        text source PK
        text holding_id PK
        text golden_id
        text product_type
        text currency
        bigint exposure_amount
        date as_of_date
    }
    client_360 {
        text load_id PK
        text golden_id PK
        text currency PK
        bigint exposure_total
        bigint personal_exposure_total
        integer personal_loan_count
        date exposure_as_of_date
        bigint deposit_total
        date deposit_as_of_date
        timestamp load_time
    }
```

## Entities

| Entity | One row per | Key | In contract |
| --- | --- | --- | --- |
| `source_client` | Client record in one source, as received. | source, local_client_id | no |
| `golden_client` | Real-world company. | golden_id | yes |
| `client_crosswalk` | Source client record and the period it mapped to a golden ID. | source, local_client_id, valid_from | yes |
| `match_decision` | Pair of source client records the rules compared. | decision_id | yes |
| `holding` | Loan, account, trade or guarantee. | source, holding_id | no |
| `person` | Individual who borrows a personal loan. | person_id | no |
| `person_client_link` | Person and company they are linked to. | person_id, golden_id | no |
| `exposure_line` | Exposure-bearing holding in one load. | load_id, source, holding_id | undecided |
| `client_360` | Client and currency in one load. | load_id, golden_id, currency | yes |

## Open questions

| # | Question | Owner |
| --- | --- | --- |
| 1 | Which identifiers does each source hold? | Source system owners |
| 2 | How are trade records linked to clients? | Head of trade finance |
| 3 | Where are golden IDs and steward decisions kept so a rebuild does not lose them? | Data management lead |
| 4 | How is a person linked to a company, and what if there are two? | Head of commercial lending |
| 5 | Does exposure mean outstanding balance, limit or net of provisions, and does it include trade? | Head of commercial lending, with the trade owner |
| 6 | Do unmatched exposure lines block the load? | Owner of the reconciliation rule |
| 7 | Is exposure_line part of the published product? | Product squad, with our review |
| 8 | Are country and status Internal or Confidential? | Data management lead |
| 9 | Does the deposit balance include term deposits and accrued interest? | Head of deposits |
