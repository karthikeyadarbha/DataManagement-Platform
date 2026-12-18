# Customer glossary (generated)

Generated from `customer.glossary.yaml` by `model_tool.py --write`. Do not edit.

| Term | Definition | Owner (role) | Status | Element | Fields | Waits on question |
| --- | --- | --- | --- | --- | --- | --- |
| Commercial client | A company that holds, or has held, a commercial product with the bank. One real-world company is one client. | Head of commercial client data | proposed |  | `golden_client.golden_id` |  |
| Golden Customer ID | The one permanent ID for a commercial client across all systems. | Head of commercial client data | proposed | CDE-01 | `golden_client.golden_id`, `client_360.golden_id` |  |
| Source client record | How one system records a client, under that system's own local client number. | Data management lead | proposed |  | `source_client.local_client_id`, `client_crosswalk.local_client_id` |  |
| Legal name | The registered name of the client. | Head of commercial client data | proposed | CDE-02 | `golden_client.legal_name`, `source_client.name` |  |
| Tax ID | The national tax number of the client. | Head of commercial client data | proposed | CDE-03 | `golden_client.tax_id`, `source_client.tax_id` |  |
| Country of incorporation | The country where the client is registered, as a two-letter ISO code. It is not the country of an address or account. | Head of commercial client data | proposed | CDE-04 | `golden_client.country`, `source_client.country` |  |
| Registration number | The number the official company registry gave the client. | Head of commercial client data | proposed | CDE-05 | `golden_client.registration_number`, `source_client.registration_number` |  |
| LEI | The 20-character global company code, where the client holds one. | Head of commercial client data | proposed | CDE-06 | `golden_client.lei`, `source_client.lei` |  |
| Client status | Whether the client record is active, merged into another, or closed. | Head of commercial client data | proposed | CDE-07 | `golden_client.status` |  |
| Industry code | The sector the client works in, from an agreed code list. The list is not yet chosen. | Head of commercial client data | proposed | CDE-08 | no field |  |
| Commercial segment | The coverage segment the client belongs to, as shown in executive reports. | Head of commercial client data | proposed | CDE-09 | no field |  |
| Parent client | The commercial client that controls this one in a group structure. | Head of commercial coverage | proposed | CDE-10 | no field |  |
| Relationship manager | The member of staff who covers the client. | Head of commercial coverage | proposed | CDE-11 | no field |  |
| Holding | A loan, account, trade or guarantee recorded under a source client record. | Data management lead | proposed |  | `holding.holding_id` |  |
| Person | An individual who borrows a personal loan and is linked to a commercial client. | Head of commercial lending | proposed |  | `person.person_id` | 4 |
| Personal loan | A personal or home loan borrowed by a person linked to a commercial client, counted in that client's exposure and marked personal. | Head of commercial lending | proposed |  | `holding.product_type`, `client_360.personal_loan_count`, `client_360.personal_exposure_total` | 4 |
| Exposure | What the bank stands to lose on a client. NOT YET DEFINED: outstanding balance, balance net of provisions, or including the undrawn limit, and with or without trade. | Head of commercial lending | proposed |  | `client_360.exposure_total`, `exposure_line.exposure_amount` | 5 |
| Outstanding loan balance | The amount the client currently owes on its loans. | Head of commercial lending | proposed | CDE-12 | `holding.outstanding_balance` | 5 |
| Credit limit | The largest amount the bank has approved the client to borrow. | Head of commercial lending | proposed | CDE-13 | `holding.credit_limit` |  |
| Days past due | The number of days the oldest unpaid amount is overdue. | Head of commercial lending | proposed | CDE-14 | `holding.days_past_due` |  |
| Internal risk grade | The bank's own rating of the client's credit risk, on an agreed grade scale. | Head of commercial lending | proposed | CDE-15 | `holding.risk_grade` |  |
| Exposure currency | The ISO currency of an amount. Amounts are not converted, so totals are kept separately for each currency. | Head of commercial lending | proposed | CDE-16 | `client_360.currency`, `holding.currency` |  |
| Exposure as-of date | The date the lending figures describe. It is not the date they were loaded. | Head of commercial lending | proposed | CDE-17 | `client_360.exposure_as_of_date` |  |
| Deposit balance | What the client holds with the bank, in the account's currency. NOT YET DEFINED: whether term deposits and accrued interest count. | Head of deposits | proposed | CDE-18 | `client_360.deposit_total`, `holding.balance` | 9 |
| Deposit as-of date | The date the deposit figures describe. | Head of deposits | proposed | CDE-19 | `client_360.deposit_as_of_date` |  |
| Trade exposure | Exposure from the client's trades and guarantees. NOT YET DEFINED, including whether it counts in Exposure. | Head of trade finance | proposed | CDE-20 | `holding.trade_exposure` | 5 |
| Counterparty link | Which commercial client a trade belongs to. | Head of trade finance | proposed | CDE-21 | `client_crosswalk.golden_id` | 2 |
| FX rate used for conversion | The rate that turns another currency into the reporting currency on a given date. No rate source is chosen. | Reference data steward | proposed | CDE-22 | no field |  |
| Certification status | Whether a product is certified for use, and whether it is certified for AI, for a given load. | Data management lead | proposed | CDE-23 | no field |  |
| Data as-of time | When the published profile was last refreshed. | Data management lead | proposed | CDE-24 | `client_360.load_time` |  |

## How terms relate

- Golden Customer ID **identifies** Commercial client
- Source client record **describes** Commercial client
- Legal name **attribute of** Commercial client
- Tax ID **attribute of** Commercial client
- Country of incorporation **attribute of** Commercial client
- Registration number **attribute of** Commercial client
- LEI **attribute of** Commercial client
- Client status **attribute of** Commercial client
- Industry code **attribute of** Commercial client
- Commercial segment **attribute of** Commercial client
- Parent client **attribute of** Commercial client
- Relationship manager **attribute of** Commercial client
- Holding **held under** Source client record
- Personal loan **is a** Holding
- Personal loan **borrowed by** Person
- Exposure **measured for** Commercial client
- Outstanding loan balance **measured for** Commercial client
- Deposit balance **measured for** Commercial client

Open questions are numbered as in [model.md](model.md).
