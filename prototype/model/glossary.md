# Customer glossary (generated)

Generated from `customer.glossary.yaml` by `model_tool.py --write`. Do not edit.

| Term | Definition | Owner (role) | Status | Element | Fields | Waits on question |
| --- | --- | --- | --- | --- | --- | --- |
| Commercial client | A company that holds, or has held, a commercial product with the bank. One real-world company is one client. | Head of commercial client data | proposed |  | `golden_client.golden_id` |  |
| Golden Party ID | Unique bank-wide identifier linking a client across all legacy systems (Commercial & Private). | Head of Client Operations | proposed | CDE-001 | `golden_client.golden_id`, `client_360.golden_id` |  |
| Source client record | How one system records a client, under that system's own local client number. | Data Management Lead | proposed |  | `source_client.local_client_id`, `client_crosswalk.local_client_id` |  |
| Corporate Legal Name | Registered legal name of the corporate borrower or counterparty. | Head of Commercial Onboarding | proposed | CDE-003 | `golden_client.legal_name`, `source_client.name` |  |
| Tax Identification Number | Government-issued tax ID (EIN/PAN/TIN); masked for general analysts. | Head of Client Operations | proposed | CDE-004 | `golden_client.tax_id`, `source_client.tax_id` |  |
| Country of incorporation | The country where the client is registered, as a two-letter ISO code. It is not the country of an address or account. | Head of commercial client data | proposed | CUS-CDE-04 | `golden_client.country`, `source_client.country` |  |
| Registration number | The number the official company registry gave the client. | Head of commercial client data | proposed | CUS-CDE-05 | `golden_client.registration_number`, `source_client.registration_number` |  |
| Legal Entity Identifier (LEI) | Global 20-character ISO 17442 code identifying a corporate legal entity. | Head of Commercial Onboarding | proposed | CDE-002 | `golden_client.lei`, `source_client.lei` |  |
| Client status | Whether the client record is active, merged into another, or closed. | Head of commercial client data | proposed | CUS-CDE-07 | `golden_client.status` |  |
| Industry Classification | Standardized NAICS/SIC economic sector code used for portfolio concentration risk. | Head of Commercial Credit | proposed | CDE-008 | no field |  |
| Commercial segment | The coverage segment the client belongs to, as shown in executive reports. | Head of commercial client data | proposed | CUS-CDE-09 | no field |  |
| Parent Corporate Group ID | Root Golden Party ID of the ultimate parent conglomerate for group exposure. | Head of Commercial Credit | proposed | CDE-005 | no field |  |
| Relationship Manager ID | Employee ID of the primary banker assigned to manage the client portfolio. The assignment of a banker to a Private Banking client is RESTRICTED-PRIVATE-VIP. | Division Sales Operations Lead | proposed | CDE-011 | no field |  |
| Holding | A loan, account, trade or guarantee recorded under a source client record. | Data Management Lead | proposed |  | `holding.holding_id` |  |
| Person | An individual who borrows a personal loan and is linked to a commercial client. | Head of Commercial Lending | proposed |  | `person.person_id` | 4 |
| Personal loan | A personal or home loan borrowed by a person linked to a commercial client, counted in that client's exposure and marked personal. | Head of Commercial Lending | proposed |  | `holding.product_type`, `client_360.personal_loan_count`, `client_360.personal_exposure_total` | 4 |
| Exposure | What the bank stands to lose on a client. NOT YET DEFINED: outstanding balance, balance net of provisions, or including the undrawn limit, and with or without trade. | Head of Commercial Lending | proposed |  | `client_360.exposure_total`, `exposure_line.exposure_amount` | 5 |
| Utilized Credit Balance | Current principal drawn and outstanding against committed credit facilities. | Head of Commercial Lending | proposed | CDE-014 | `holding.outstanding_balance` | 5 |
| Credit limit | The largest amount the bank has approved the client to borrow. | Head of Commercial Lending | proposed | CUS-CDE-13 | `holding.credit_limit` |  |
| Days past due | The number of days the oldest unpaid amount is overdue. | Head of Commercial Lending | proposed | CUS-CDE-14 | `holding.days_past_due` |  |
| Credit Risk Rating (PD) | Internal Probability of Default grade assigned by Credit Risk. | Chief Credit Officer | proposed | CDE-016 | `holding.risk_grade` |  |
| Exposure currency | The ISO currency of an amount. Amounts are not converted, so totals are kept separately for each currency. | Head of Commercial Lending | proposed | CUS-CDE-16 | `client_360.currency`, `holding.currency` |  |
| Exposure as-of date | The date the lending figures describe. It is not the date they were loaded. | Head of Commercial Lending | proposed | CUS-CDE-17 | `client_360.exposure_as_of_date` |  |
| Deposit balance | What the client holds with the bank, in the account's currency. NOT YET DEFINED: whether term deposits and accrued interest count. | Head of deposits | proposed | CUS-CDE-18 | `client_360.deposit_total`, `holding.balance` | 9 |
| Deposit as-of date | The date the deposit figures describe. | Head of deposits | proposed | CUS-CDE-19 | `client_360.deposit_as_of_date` |  |
| Trade exposure | Exposure from the client's trades and guarantees. NOT YET DEFINED, including whether it counts in Exposure. | Head of Trade Finance | proposed | CUS-CDE-20 | `holding.trade_exposure` | 5 |
| Counterparty link | Which commercial client a trade belongs to. | Head of Trade Finance | proposed | CUS-CDE-21 | `client_crosswalk.golden_id` | 2 |
| FX rate used for conversion | The rate that turns another currency into the reporting currency on a given date. No rate source is chosen. | Reference data steward | proposed | CUS-CDE-22 | no field |  |
| Certification status | Whether a product is certified for use, and whether it is certified for AI, for a given load. | Data Management Lead | proposed | CUS-CDE-23 | no field |  |
| Data as-of time | When the published profile was last refreshed. | Data Management Lead | proposed | CUS-CDE-24 | `client_360.load_time` |  |
| Ultimate Beneficial Owner (UBO) | Natural person(s) owning/controlling ≥ 25% of a corporate entity. | Head of Financial Crime / KYC | proposed | CDE-006 | no field |  |
| KYC / KYB Verification Status | Current compliance state ( VERIFIED , PENDING , EXPIRED , RESTRICTED ). | Head of Financial Crime / KYC | proposed | CDE-007 | no field |  |
| Private Client VIP Flag | Indicator denoting HNW/UHNW client requiring strict secrecy and masking. | Head of Private Banking | proposed | CDE-009 | no field |  |
| Private Client Risk Appetite | Assessed suitability tier ( CONSERVATIVE , BALANCED , GROWTH , AGGRESSIVE ). | Head of Private Wealth Advisory | proposed | CDE-010 | no field |  |
| Master Credit Facility ID | Unique identifier of the overarching credit agreement governing sub-loans. | Head of Commercial Lending | proposed | CDE-012 | no field |  |
| Total Committed Exposure | ∑(Approved Facility Limits) across all active facilities for a corporate group. | Head of Commercial Credit | proposed | CDE-013 | no field |  |
| Available Undrawn Limit | Total Committed Exposure − Utilized Credit Balance. | Head of Commercial Lending | proposed | CDE-015 | no field |  |
| Covenant Compliance Status | Borrower adherence to financial covenants ( IN_COMPLIANCE , BREACH , WAIVED ). | Head of Commercial Credit | proposed | CDE-017 | no field |  |
| Pledged Collateral Value | Latest appraised market value of assets securing credit facilities. | Head of Collateral Management | proposed | CDE-018 | no field |  |
| BIAN Product Code | Standardized BIAN taxonomy code mapped from legacy mainframe product IDs. | Head of Product Management | proposed | CDE-019 | no field |  |
| Current Account Balance | End-of-day or intraday cleared deposit balance in account currency. | Head of Cash Management | proposed | CDE-020 | no field |  |
| Assets Under Management | Total market value of investments and deposits managed for a Private Client. | Head of Private Banking | proposed | CDE-021 | no field |  |
| Trade Finance LC Exposure | Total contingent liability under active commercial Letters of Credit. | Head of Trade Finance | proposed | CDE-022 | no field |  |
| MNPI Wall-Cross Indicator | Flag restricting cross-division visibility due to Material Non-Public Information. | Head of Compliance | proposed | CDE-023 | no field |  |
| Data Processing Consent | Explicit customer consent state for analytics and AI personalization. | Data Protection Officer (DPO) | proposed | CDE-024 | no field |  |
| Product Trust Score | Rolling 30-day weighted DAMA data quality score (0–100%). | Data Management Lead | proposed | CDE-025 | no field |  |

## How terms relate

- Golden Party ID **identifies** Commercial client
- Source client record **describes** Commercial client
- Corporate Legal Name **attribute of** Commercial client
- Tax Identification Number **attribute of** Commercial client
- Country of incorporation **attribute of** Commercial client
- Registration number **attribute of** Commercial client
- Legal Entity Identifier (LEI) **attribute of** Commercial client
- Client status **attribute of** Commercial client
- Industry Classification **attribute of** Commercial client
- Commercial segment **attribute of** Commercial client
- Parent Corporate Group ID **attribute of** Commercial client
- Relationship Manager ID **attribute of** Commercial client
- Holding **held under** Source client record
- Personal loan **is a** Holding
- Personal loan **borrowed by** Person
- Exposure **measured for** Commercial client
- Utilized Credit Balance **measured for** Commercial client
- Deposit balance **measured for** Commercial client

Open questions are numbered as in [model.md](model.md).
