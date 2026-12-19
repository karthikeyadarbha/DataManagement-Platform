# Draft rules from BCBS 239

**Proposed. No person has reviewed these rules.** A model drafted them; a script confirmed that each quote is in the place cited, not that the rule reads it correctly.

Source: Principles for effective risk data aggregation and risk reporting, Basel Committee on Banking Supervision, January 2013. [PDF](https://www.bis.org/publications/201301-guidelines-principles-effective-risk-data-aggregation-and-risk-reporting.pdf). Quotes are brief excerpts.

Addressed to systemically important banks. Confirm whether it applies to this bank (paragraphs 13 to 15).

22 rules. Today: met 0, partly 12, not yet 10.

| Rule | What it requires | Check | Today |
| --- | --- | --- | --- |
| B239-01 | Every published field has a business owner role and an IT owner role. | partly | partly |
| B239-02 | Each source value is current and matches the definition of its term. | partly | partly |
| B239-03 | Every published business field links to one approved glossary term. | automatic | not yet |
| B239-04 | Each real-world client has exactly one active Golden Customer ID, and it does not change between loads. | partly | partly |
| B239-05 | Each load's exposure equals the source total per currency, and every difference is listed with a reason. | automatic | partly |
| B239-06 | Each published field names the one source it is taken from. | partly | partly |
| B239-07 | Every manual step that changes risk data is recorded and controlled. | person | partly |
| B239-08 | Every quality check result is stored, and a failure opens an action with an owner. | partly | not yet |
| B239-09 | Each load records how much data is missing or unmatched, by source, and explains it. | automatic | partly |
| B239-10 | Client exposure includes material off-balance-sheet items, such as guarantees and trade instruments. | partly | not yet |
| B239-11 | The published product states how exposure is calculated. | person | not yet |
| B239-12 | Exposure per client is published by an agreed time and shows its as-of date. | automatic | partly |
| B239-13 | Exposure can be totalled by country and by industry as of a chosen date. | automatic | not yet |
| B239-14 | Every manual match decision records who, when, the criteria used and the reason. | automatic | not yet |
| B239-15 | Every validation rule is listed with its ID, logic, limit and owner. | partly | partly |
| B239-16 | Each load produces an exceptions report that a named role reviews. | partly | not yet |
| B239-17 | Every quality limit has a written reason and an owner who approved it. | person | not yet |
| B239-18 | Every risk data field is listed with a classification and a glossary term, in published and internal tables. | automatic | partly |
| B239-19 | The product states what it does not cover. | person | partly |
| B239-20 | Each data process has an agreed service level, and confidentiality, integrity and availability policies apply to it. | person | partly |
| B239-21 | Tax ID and `RESTRICTED-PRIVATE-VIP` fields are masked for everyone without a role that may see them. | automatic | not yet |
| B239-22 | Someone who did not build the pipeline or its checks validates them. | person | not yet |

## B239-01. Every published field has a business owner role and an IT owner role.

> Roles and responsibilities should be established as they relate to the ownership and quality of risk data and information for both the business and IT functions. (paragraph 34)

- **Fields:** all published fields
- **Check:** partly
- **Passes:** client_360.exposure_total names Head of commercial lending and an IT owner.
- **Fails:** A published field with no owner, or with a business owner only.
- **Today (partly):** Glossary terms and the contract name owner roles. No person is named, and IT ownership is not recorded per field.
- **To settle:** Is a role enough, or must a person be named?
- **Steward:** agree / change / reject:

## B239-02. Each source value is current and matches the definition of its term.

> ensuring data is correctly entered by the relevant front office unit, kept current and aligned with the data definitions (paragraph 34)

- **Fields:** golden_client.legal_name, golden_client.country, golden_client.tax_id
- **Check:** partly, existing rule CUS-VAL-01
- **Passes:** A country value that is a two-letter ISO code of the country of incorporation.
- **Fails:** The country of a mailing address held as the country of incorporation.
- **Today (partly):** CUS-VAL-01 tests format. Nothing tests that a value means what the definition says.
- **To settle:** Who samples values against the definition, and how often?
- **Steward:** agree / change / reject:

## B239-03. Every published business field links to one approved glossary term.

> a bank should have a “dictionary” of the concepts used, such that data is defined consistently across an organisation. (paragraph 37)

- **Fields:** all published fields
- **Check:** automatic
- **Passes:** golden_client.tax_id links to the approved term Tax ID.
- **Fails:** A published field with no term, or whose term is not approved.
- **Today (not yet):** 30 terms, none approved. 21 of 39 published fields have no term, many of them load and matching columns.
- **To settle:** Do technical columns such as load_id need a term?
- **Steward:** agree / change / reject:

## B239-04. Each real-world client has exactly one active Golden Customer ID, and it does not change between loads.

> as well as use of single identifiers and/or unified naming conventions for data including legal entities, counterparties, customers and accounts. (paragraph 33)

- **Fields:** golden_client.golden_id, golden_client.tax_id, golden_client.country
- **Check:** partly, existing rule CUS-UNQ-01
- **Passes:** The same client keeps the same ID after a rebuild.
- **Fails:** Two active IDs for one country and Tax ID, or an ID that moves to another client.
- **Today (partly):** The spike matches on Tax ID only, and its golden IDs can change between loads.
- **To settle:** Where are IDs and steward decisions kept (open question 3)?
- **Steward:** agree / change / reject:

## B239-05. Each load's exposure equals the source total per currency, and every difference is listed with a reason.

> Risk data should be reconciled with bank’s sources, including accounting data where appropriate, to ensure that the risk data is accurate. (paragraph 36)
>
> reconciliation means the process of comparing items or outcomes and explaining the differences. (footnote 17)

- **Fields:** client_360.exposure_total, client_360.currency
- **Check:** automatic, existing rule CUS-REC-01
- **Passes:** Source total 100, published 97, and 3 listed as unmatched with the records and reason.
- **Fails:** Source total 100, published 97, and nothing says where 3 went.
- **Today (partly):** The spike check adds unmatched amounts back to make totals agree. The published table does not hold them. Nothing is reconciled to accounting data.
- **To settle:** The design asks for exact equality and blocks the load. An explained difference may be acceptable (open question 6).
- **Steward:** agree / change / reject:

## B239-06. Each published field names the one source it is taken from.

> A bank should strive towards a single authoritative source for risk data per each type of risk. (paragraph 36)

- **Fields:** golden_client.legal_name, golden_client.country, golden_client.lei
- **Check:** partly
- **Passes:** Legal name is documented as coming from the reference extract.
- **Fails:** Two sources can supply a field and no order of preference is written down.
- **Today (partly):** The model lists which sources hold each client field, several still to be confirmed.
- **To settle:** Which source wins when they disagree?
- **Steward:** agree / change / reject:

## B239-07. Every manual step that changes risk data is recorded and controlled.

> it should have effective mitigants in place (eg end-user computing policies and procedures) and other effective controls that are consistently applied across the bank’s processes. (paragraph 36)

- **Fields:** match_decision.decision, match_decision.decided_by
- **Check:** person
- **Today (partly):** The contract has a match decision table. No control over manual steps is written down, and a rebuild could lose decisions.
- **To settle:** Which spreadsheets or desktop tools feed these sources today?
- **Steward:** agree / change / reject:

## B239-08. Every quality check result is stored, and a failure opens an action with an owner.

> Supervisors expect banks to measure and monitor the accuracy of data and to develop appropriate escalation channels and action plans to be in place to rectify poor data quality. (paragraph 40)

- **Fields:** all published fields
- **Check:** partly
- **Passes:** A failed check appears with its owner, action and date.
- **Fails:** A check fails and only a line on a screen records it.
- **Today (not yet):** The spike prints results and stores none. There is no escalation.
- **To settle:** Who receives an escalation, and in what time?
- **Steward:** agree / change / reject:

## B239-09. Each load records how much data is missing or unmatched, by source, and explains it.

> Supervisors expect banks to produce aggregated risk data that is complete and to measure and monitor the completeness of their risk data. (paragraph 43)
>
> with any exceptions identified and explained. (paragraph 43)

- **Fields:** golden_client.tax_id, client_360.exposure_total
- **Check:** automatic, existing rule CUS-CMP-01
- **Passes:** Lending shows 1.2% blank Tax IDs, within the limit, with the amount they hold.
- **Fails:** Records drop out of client totals and no count or amount is reported.
- **Today (partly):** CUS-CMP-01 counts blank Tax IDs. Unmatched amounts are not stored with the published data.
- **To settle:** Should the limit be on the amount left out as well as the number of records?
- **Steward:** agree / change / reject:

## B239-10. Client exposure includes material off-balance-sheet items, such as guarantees and trade instruments.

> should include all material risk exposures, including those that are off-balance sheet. (paragraph 41)

- **Fields:** client_360.exposure_total
- **Check:** partly, existing rule CUS-REC-01
- **Passes:** A client's guarantee is counted in exposure, or listed as immaterial with a reason.
- **Fails:** A material guarantee is missing from the client's exposure.
- **Today (not yet):** Trade records are never attached to a client, and whether trade counts is undecided (open question 5).
- **To settle:** What amount is material, and which instruments are off-balance sheet here?
- **Steward:** agree / change / reject:

## B239-11. The published product states how exposure is calculated.

> each system should make clear the specific approach used to aggregate exposures for any given risk measure (paragraph 42)

- **Fields:** client_360.exposure_total, client_360.personal_exposure_total
- **Check:** person
- **Today (not yet):** The term Exposure says it is not yet defined (open question 5).
- **To settle:** Outstanding balance, net of provisions, or including the undrawn limit?
- **Steward:** agree / change / reject:

## B239-12. Exposure per client is published by an agreed time and shows its as-of date.

> able to produce aggregate risk information on a timely basis to meet all risk management reporting requirements. (paragraph 44)
>
> The aggregated credit exposure to a large corporate borrower. (paragraph 46)

- **Fields:** client_360.exposure_total, client_360.exposure_as_of_date
- **Check:** automatic, existing rule CUS-TIM-01
- **Passes:** Files land by 06:00 next day and each total carries its as-of date.
- **Fails:** A late file leaves yesterday's total shown without saying so.
- **Today (partly):** A 06:00 next-day limit is proposed and as-of dates are in the contract. Lateness is not checked.
- **To settle:** Is next-day fast enough for a large borrower in a stress event?
- **Steward:** agree / change / reject:

## B239-13. Exposure can be totalled by country and by industry as of a chosen date.

> industry credit exposures as of a specified date based on a list of industry types across all business lines and geographic areas. (paragraph 50)

- **Fields:** golden_client.country, client_360.exposure_total, client_360.exposure_as_of_date
- **Check:** automatic
- **Passes:** Total exposure for a list of industries at a given date can be produced.
- **Fails:** A client has no industry code, so it cannot be placed.
- **Today (not yet):** Country is published. No industry field exists, because no source is named for it.
- **To settle:** Which industry code list, and from which source?
- **Steward:** agree / change / reject:

## B239-14. Every manual match decision records who, when, the criteria used and the reason.

> When expert judgment is applied, supervisors expect that the process be clearly documented and transparent so as to allow for an independent review of the process followed and the criteria used in the decision-making process. (paragraph 25)

- **Fields:** match_decision.decided_by, match_decision.decided_at, match_decision.rule_used
- **Check:** automatic
- **Passes:** A manual match with name, date, rule and a written reason.
- **Fails:** A manual match with no reason.
- **Today (not yet):** The contract holds who, when and rule used. It has no field for a reason.
- **To settle:** Add a reason column to match_decision?
- **Steward:** agree / change / reject:

## B239-15. Every validation rule is listed with its ID, logic, limit and owner.

> including an inventory of the validation rules that are applied to quantitative information. (paragraph 53)

- **Fields:** all published fields
- **Check:** partly
- **Passes:** Each rule ID in the contract has its logic, limit and owner in one list.
- **Fails:** A check runs that is in no list, or a listed rule has no check.
- **Today (partly):** Six rule IDs are in the contract; their wording is in document 02. The portal does not hold or approve rules.
- **To settle:** Should the list live in the portal?
- **Steward:** agree / change / reject:

## B239-16. Each load produces an exceptions report that a named role reviews.

> Integrated procedures for identifying, reporting and explaining data errors or weaknesses in data integrity via exceptions reports. (paragraph 53)

- **Fields:** all published fields
- **Check:** partly
- **Passes:** An exceptions report lists failed records by rule, with explanations.
- **Fails:** Errors are found but not listed anywhere a person looks.
- **Today (not yet):** No exceptions report is produced.
- **To settle:** Who reviews it, and by when?
- **Steward:** agree / change / reject:

## B239-17. Every quality limit has a written reason and an owner who approved it.

> A bank should be able to support the rationale for accuracy requirements. (paragraph 56)

- **Fields:** all published fields
- **Check:** person
- **Today (not yet):** Limits of 2%, 99.5% and 98% are proposed, with no reason or approval recorded against them.
- **To settle:** Which owner approves each limit?
- **Steward:** agree / change / reject:

## B239-18. Every risk data field is listed with a classification and a glossary term, in published and internal tables.

> A bank should develop an inventory and classification of risk data items which includes a reference to the concepts used to elaborate the reports. (paragraph 67)

- **Fields:** source_client.tax_id, holding.balance, exposure_line.exposure_amount
- **Check:** automatic
- **Passes:** source_client.tax_id is classified CONFIDENTIAL-COMM, like the published Tax ID.
- **Fails:** An internal copy of a confidential field has no classification.
- **Today (partly):** Published fields are classified. Nine fields in unpublished tables that share a term with them are not.
- **To settle:** Does the paragraph's "classification" mean sensitivity, or grouping of data items?
- **Steward:** agree / change / reject:

## B239-19. The product states what it does not cover.

> in terms of coverage (eg risks not captured or subsidiaries not included) (paragraph 30)

- **Fields:** client_360.exposure_total
- **Check:** person
- **Today (partly):** Open questions record some gaps. The product publishes no statement of coverage.
- **To settle:** Which risks, entities and sources are outside it?
- **Steward:** agree / change / reject:

## B239-20. Each data process has an agreed service level, and confidentiality, integrity and availability policies apply to it.

> The framework should include agreed service level standards for both outsourced and in-house risk data-related processes, and a firm’s policies on data confidentiality, integrity and availability (paragraph 27)

- **Fields:** all published fields
- **Check:** person
- **Today (partly):** One freshness level is proposed and fields are classified. No service levels are agreed.
- **To settle:** Which bank policies apply? They are needed to draft rules of their own.
- **Steward:** agree / change / reject:

## B239-21. Tax ID and `RESTRICTED-PRIVATE-VIP` fields are masked for everyone without a role that may see them.

> Risk management reports should be distributed to the relevant parties while ensuring confidentiality is maintained. (principle 11)

- **Fields:** golden_client.tax_id
- **Check:** automatic
- **Passes:** A user without the steward or audit role sees a masked Tax ID.
- **Fails:** That user sees the full Tax ID.
- **Today (not yet):** The contract says Tax ID is masked. Masking is not built.
- **To settle:** The principle speaks of reports. Applying it to data access is our reading.
- **Steward:** agree / change / reject:

## B239-22. Someone who did not build the pipeline or its checks validates them.

> This validation should be independent and review the bank’s compliance with the Principles in this document. (paragraph 29)

- **Fields:** all published fields
- **Check:** person
- **Today (not yet):** The spike's code, checks and tests were written together by a model, and no independent person has validated them.
- **To settle:** Which function does independent validation?
- **Steward:** agree / change / reject:

## Paragraphs with no rule

Check this list: a requirement may be hiding in it.

| Paragraphs | Why |
| --- | --- |
| 22, 23, 24 | Trade-offs, materiality and forward-looking reporting: policy choices to settle before a rule can be written. |
| 26, 28, 31 | Board and senior management oversight: no data rule. |
| 32 | Business continuity planning: belongs to operational resilience. |
| 35, 51, 52 | Introductions that restate the principles. |
| 38, 39 | Balance of manual and automated steps and process documentation: partly covered by B239-07; documentation duty still to draft. |
| 45, 47, 48, 49 | Speed in stress and ad hoc requests: need the bank's reporting requirements. |
| 54, 55 | Approximations and senior management's precision requirements: need those requirements. |
| 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 68, 69, 70, 71, 72, 73 | Content, clarity, frequency and distribution of risk reports: the prototype produces no reports. |

Paragraphs 74 to 83 and Principles 12 to 14 are addressed to supervisors.
