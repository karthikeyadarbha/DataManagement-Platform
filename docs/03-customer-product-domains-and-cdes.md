# Customer product: data domains and critical data elements

Dec 16, 2026 · @Kartheek Darbha

## In plain words: what a data domain and a critical data element are

A data domain is a business area that owns a group of related data. A critical data element is one piece of data that the business cannot afford to get wrong.

Think of a domain as a department's filing cabinet. A critical data element is one file in that cabinet that would cause harm if it were wrong, such as a client's legal name on a regulatory return.

- **Domain:** a business area with one accountable owner, for example lending or deposits.
- **Critical data element (CDE):** a field that drives a regulatory report, a credit or onboarding decision, a client link or an executive number.
- **Domain owner:** the executive accountable for that area's data.

The business decides which elements are critical. We propose a short list and test it against written criteria. Nothing here is final until each domain owner confirms it.

## Data domains: six feed Client 360, two are left out for now

Six business domains supply the Customer product. The platform runs governance metadata, which certifies the result.

*Diagram: Six business domains feed Client 360, and governance certifies the result (Domain map: six domains feed Client 360; two are left out)*

Read left to right: each domain feeds the Client 360 profile. Grey boxes are the domains we considered and left out for now.

| Domain | What it covers for this product | Verdict | Proposed owner (role) | Source in the trial |
| --- | --- | --- | --- | --- |
| Client identity | One ID and legal identity per client | Needed | Head of commercial client data | Reference extract, lending, deposits, trade |
| Client relationships | Group structures and relationship manager coverage | Needed | Head of commercial coverage | Not yet sourced: group structures and coverage |
| Lending and credit | Loan balances, limits, arrears and risk grade | Needed | Head of commercial lending | Lending system |
| Deposits | Balances and accounts per client | Needed | Head of deposits | Deposit system |
| Trade and counterparties | Trade exposure and links to the client, scoped to those two | Needed, scoped | Head of trade finance | Trade system |
| Reference and classification | Country, currency and industry codes, FX rates, BIAN tags | Needed | Reference data steward | Reference store |
| Governance metadata | Certification status, freshness, quality scores, owners | Needed, platform-run | Data management lead | Platform checks |
| Collateral and guarantors | Collateral held and guarantor links | Premature | Head of credit risk (proposed) | Not sourced in the trial |
| Treasury | Treasury deals with clients | Not needed for this product | Head of treasury | None |

Owners are roles, not people. The bank assigns names in Stage 1.

### BIAN anchor per domain

BIAN gives a named object or service to five of the nine domains. Trade has none found, and reference data relies on standard code lists.

| Domain | BIAN anchor | Fit | Gap |
| --- | --- | --- | --- |
| Client identity | Party object; Party Reference Data Directory | Strong | Field list comes from sources, not BIAN |
| Client relationships | Customer Relationship Management | Partial | No group hierarchy found |
| Lending and credit | Loan family; Customer Credit Rating | Strong | None found |
| Deposits | Savings Account; Term Deposit | Strong | None found |
| Trade and counterparties | None found | None found | No trade or counterparty domain found |
| Reference and classification | None; standard code lists instead | Not BIAN | ISO country and currency lists |
| Governance metadata | None | Not BIAN | Platform-run |
| Collateral and guarantors | Collateral object; Facility object | Partial | Guarantor domain not found |
| Treasury | Not searched | Not searched | Not needed for this product |

Names come from the [BIAN v10.0 value chain view](https://bian.org/servicelandscape-10-0-0/views/view_51974.html). The [Service Landscape page](https://bian.org/deliverables/service-landscape/) for release 14.0 names no Party, Loan or Deposit domain, so confirm every name against 14.0 before the design freezes.

## Criteria: what makes an element critical

An element is critical when a wrong value would fail at least one test below. The business applies these tests; we only propose the answers.

| Test | Question to ask | Example in this product | Effect |
| --- | --- | --- | --- |
| C1 Regulatory | Does it feed a risk, capital or regulatory return? | Exposure and its as-of date, for BCBS 239 risk numbers | Makes it critical |
| C2 Decision | Does it drive a credit, pricing, onboarding or sanctions decision? | Country of incorporation, for sanctions checks | Makes it critical |
| C3 Link | Does it join records, or set who the client is? | Golden Party ID and parent corporate group | Makes it critical |
| C4 Executive | Does it appear in a number that executives review? | Total exposure in the month-end pack | Makes it critical |
| C5 Protected | Is it personal or confidential? | Tax ID | Sets masking; does not make it critical |
| C6 AI | Does an AI use case read it? | Any field the AI reader sees | Sets certification; does not make it critical |

Two rules keep the list short:

- An element passes when it meets at least one of C1 to C4. Each domain owner confirms the result.
- Elements that fail every test stay in the catalog with normal controls. Examples are the BIAN service tag, the product type on a trade, and free-text notes.

The list below applies these tests to the Customer product.

## Critical data elements: 24 proposed, by domain

We propose 24 critical data elements across six domains and governance. Nine are in the division register (CPB-DG-ART-003 version 1.1, a draft) and take its ID, name, definition and classification: their IDs start CDE-. The other 15 are specific to this product and start CUS-CDE-. CONFIDENTIAL-COMM is the default for client data, and FX rates are PUBLIC. The register also names an accountable owner for each of its nine, which can differ from the domain owner above.

### Client identity: 9 elements

| ID | Critical data element | Plain meaning | Tests met | Sensitivity | Quality rule |
| --- | --- | --- | --- | --- | --- |
| CDE-001 | Golden Party ID | Unique bank-wide identifier linking a client across all legacy systems (Commercial & Private). | C3 | INTERNAL | One active ID per country and Tax ID |
| CDE-003 | Corporate Legal Name | Registered legal name of the corporate borrower or counterparty. | C1, C2, C4 | CONFIDENTIAL-COMM | Same across sources, or survivorship order applied |
| CDE-004 | Tax Identification Number | Government-issued tax ID (EIN/PAN/TIN); masked for general analysts. | C2 | CONFIDENTIAL-COMM | Completeness under 2%; valid for the country |
| CUS-CDE-04 | Country of incorporation | Where the client is registered | C1, C2 | CONFIDENTIAL-COMM | On the ISO country list; same across sources |
| CUS-CDE-05 | Registration number | The official company registry number | C3 | CONFIDENTIAL-COMM | Present for registered clients; unique per country |
| CDE-002 | Legal Entity Identifier (LEI) | Global 20-character ISO 17442 code identifying a corporate legal entity. | C1, C3 | CONFIDENTIAL-COMM | Valid check digits; present where held |
| CUS-CDE-07 | Client status | Active, merged or closed | C3 | CONFIDENTIAL-COMM | One active record per client |
| CDE-008 | Industry Classification | Standardized NAICS/SIC economic sector code used for portfolio concentration risk. | C1 | INTERNAL | On the agreed code list (NAICS or SIC, to confirm) |
| CUS-CDE-09 | Commercial segment | The coverage segment shown in executive reports | C4 | CONFIDENTIAL-COMM | One value per client |

### Client relationships: 2 elements

| ID | Critical data element | Plain meaning | Tests met | Sensitivity | Quality rule |
| --- | --- | --- | --- | --- | --- |
| CDE-005 | Parent Corporate Group ID | Root Golden Party ID of the ultimate parent conglomerate for group exposure. | C1, C3 | CONFIDENTIAL-COMM | No loops; one parent per client |
| CDE-011 | Relationship Manager ID | Employee ID of the primary banker assigned to manage the client portfolio. The assignment of a banker to a Private Banking client is RESTRICTED-PRIVATE-VIP. | C2 | INTERNAL | Every active client has one |

### Lending and credit: 6 elements

| ID | Critical data element | Plain meaning | Tests met | Sensitivity | Quality rule |
| --- | --- | --- | --- | --- | --- |
| CDE-014 | Utilized Credit Balance | Current principal drawn and outstanding against committed credit facilities. | C1, C4 | CONFIDENTIAL-COMM | Reconciles to the lending total |
| CUS-CDE-13 | Credit limit | The largest approved exposure | C1, C2 | CONFIDENTIAL-COMM | Reconciles to the lending total |
| CUS-CDE-14 | Days past due | How late the payments are | C1, C2 | CONFIDENTIAL-COMM | Whole number, zero or more; reconciles |
| CDE-016 | Credit Risk Rating (PD) | Internal Probability of Default grade assigned by Credit Risk. | C2 | CONFIDENTIAL-COMM | On the agreed grade scale; changes dated |
| CUS-CDE-16 | Exposure currency | The currency of the lending figures | C1 | CONFIDENTIAL-COMM | On the ISO currency list |
| CUS-CDE-17 | Exposure as-of date | The date the lending figures describe | C1 | CONFIDENTIAL-COMM | Present; never later than the load date |

### Deposits: 2 elements

| ID | Critical data element | Plain meaning | Tests met | Sensitivity | Quality rule |
| --- | --- | --- | --- | --- | --- |
| CUS-CDE-18 | Deposit balance | What the client holds with us, in its currency | C1, C4 | CONFIDENTIAL-COMM | Reconciles to the deposit total |
| CUS-CDE-19 | Deposit as-of date | The date the deposit figures describe | C4 | CONFIDENTIAL-COMM | Present; never later than the load date |

### Trade and counterparties: 2 elements

| ID | Critical data element | Plain meaning | Tests met | Sensitivity | Quality rule |
| --- | --- | --- | --- | --- | --- |
| CUS-CDE-20 | Trade exposure | Exposure from trades and guarantees | C1 | CONFIDENTIAL-COMM | Reconciles to the trade total |
| CUS-CDE-21 | Counterparty link | Which client each trade belongs to | C3 | CONFIDENTIAL-COMM | Every trade matched, or in the steward queue |

### Reference and classification: 1 element

| ID | Critical data element | Plain meaning | Tests met | Sensitivity | Quality rule |
| --- | --- | --- | --- | --- | --- |
| CUS-CDE-22 | FX rate used for conversion | The rate that turns other currencies into the reporting currency | C1 | PUBLIC | One rate per currency per date |

### Governance metadata: 2 elements

| ID | Critical data element | Plain meaning | Tests met | Sensitivity | Quality rule |
| --- | --- | --- | --- | --- | --- |
| CUS-CDE-23 | Certification status | Whether a product is certified, and for AI | C2 | CONFIDENTIAL-COMM | Only certified products feed AI readers |
| CUS-CDE-24 | Data as-of time | When the published profile was last refreshed | C4 | INTERNAL | Shown on every page; timeliness rule applies |

The Executive Trust Score is a combined measure, not a data element, so it is not listed. It waits until its formula is agreed.

### Division register elements this product does not carry

The register has 25 elements and this product matches nine. Three of the other 16 are close to one of ours but are not the same, so both are kept.

| Register element | Our element | Difference |
| --- | --- | --- |
| CDE-013 Total Committed Exposure | CUS-CDE-13 Credit limit | Theirs is per corporate group, ours per client |
| CDE-020 Current Account Balance | CUS-CDE-18 Deposit balance | Theirs covers current accounts only |
| CDE-022 Trade Finance LC Exposure | CUS-CDE-20 Trade exposure | Ours includes guarantees as well as letters of credit |

The other 13 are Ultimate Beneficial Owner (CDE-006), KYC / KYB Verification Status (007), Private Client VIP Flag (009), Private Client Risk Appetite (010), Master Credit Facility ID (012), Available Undrawn Limit (015), Covenant Compliance Status (017), Pledged Collateral Value (018), BIAN Product Code (019), Assets Under Management (021), MNPI Wall-Cross Indicator (023), Data Processing Consent (024) and Product Trust Score (025).

### BIAN anchor for each CDE

Nineteen of the 24 elements have a BIAN object or service domain. Five have none: industry code, trade exposure, FX rate, certification status and data as-of time.

| ID | Critical data element | BIAN anchor | Fit | Code list or standard |
| --- | --- | --- | --- | --- |
| CDE-001 | Golden Party ID | Party object | Partial | Our own key |
| CDE-003 | Corporate Legal Name | Party object | Strong | None |
| CDE-004 | Tax Identification Number | Party object | Strong | Tax number format by country |
| CUS-CDE-04 | Country of incorporation | Party object | Strong | ISO country list |
| CUS-CDE-05 | Registration number | Party object | Strong | National company registry |
| CDE-002 | Legal Entity Identifier (LEI) | Party object | Strong | LEI standard |
| CUS-CDE-07 | Client status | Party object | Strong | Our status list |
| CDE-008 | Industry Classification | None found | None found | NAICS or SIC, to choose |
| CUS-CDE-09 | Commercial segment | Customer Relationship Management | Partial | Bank’s own segment list |
| CDE-005 | Parent Corporate Group ID | Party object | Partial | No group hierarchy found |
| CDE-011 | Relationship Manager ID | Customer Relationship Management | Strong | Staff ID |
| CDE-014 | Utilized Credit Balance | Loan | Strong | ISO currency list |
| CUS-CDE-13 | Credit limit | Facility object | Strong | ISO currency list |
| CUS-CDE-14 | Days past due | Loan | Strong | Whole number |
| CDE-016 | Credit Risk Rating (PD) | Customer Credit Rating | Strong | Agreed grade scale |
| CUS-CDE-16 | Exposure currency | Facility object | Strong | ISO currency list |
| CUS-CDE-17 | Exposure as-of date | Loan | Strong | Calendar date |
| CUS-CDE-18 | Deposit balance | Savings Account; Term Deposit | Strong | ISO currency list |
| CUS-CDE-19 | Deposit as-of date | Savings Account; Term Deposit | Strong | Calendar date |
| CUS-CDE-20 | Trade exposure | None found | None found | ISO currency list; trade search still open |
| CUS-CDE-21 | Counterparty link | Party object | Partial | No counterparty domain found |
| CUS-CDE-22 | FX rate used for conversion | None found | None found | ISO currency list; rate source to choose |
| CUS-CDE-23 | Certification status | Not BIAN | Not BIAN | Platform rule |
| CUS-CDE-24 | Data as-of time | Not BIAN | Not BIAN | Platform rule |

The BIAN pages checked give object and service names, not a field-level list. The element list therefore still comes from the business and the source systems.

## Business decisions: a checklist for each domain owner

Each owner works through their tasks before the Stage 1 freeze. Record each answer as a comment on this doc.

**Client identity owner**

- [ ] Confirm the nine client identity elements, and add any element the business uses that is missing.
- [ ] Confirm the survivorship order for legal name, with the reference extract first (proposal).
- [ ] Choose NAICS or SIC for CDE-008.
- [ ] Decide how a sole trader's legal name is classified; the division scheme has no personal-data tag.

**Client relationships owner**

- [ ] Name the source of group structures; the trial does not have one yet.
- [ ] Name the source of relationship manager coverage for CDE-011; the trial does not have one yet.

**Lending and credit owner**

- [ ] Define exposure for Client 360: gross balance, net of provisions, or including undrawn limit.
- [ ] Confirm the six lending elements, and who may see the credit risk rating (CDE-016).
- [ ] Confirm whether days past due (CUS-CDE-14) shows to relationship managers or to credit only.
- [ ] Decide whether personal loans count in CDE-014, whose definition covers committed credit facilities only.

**Deposits owner**

- [ ] Define the deposit balance: whether term deposits and accrued interest count.

**Trade owner**

- [ ] Define trade exposure (CUS-CDE-20) and the rule that links a trade to a client (CUS-CDE-21).

**Reference data steward**

- [ ] Choose the FX rate source and the date convention for CUS-CDE-22.
- [ ] Confirm the country, currency and industry code lists.

**Data management lead**

- [ ] Confirm the division’s classification scheme (CPB-DG-STD-001, a draft), including MNPI-WALLED.
- [ ] Confirm the six tests in the criteria section.
- [ ] Name one steward for each domain, so every critical element has a person to call.

## Sources and gaps: where the list came from and what is missing

The list draws on three inputs: the Experiment Canvas for business terms and stakeholder needs, the Customer product technical design for fields and trial sources, and the synthetic trial data. The canvas names business terms such as Client 360, exposure and Golden Customer ID, but it does not list data elements. The list is therefore our proposal.

- Commercial Data Management Platform Experiment Canvas, uploaded file, pages 2 to 5: stakeholder needs, the metadata terms and the BAU routines.
- [Customer product technical design](https://claude.ai/artifact/PTeogYJf3fFcmceEFMhioo): the fields, sources and matching rules.
- [Design paper for the Commercial Data Management Platform](https://claude.ai/artifact/RWyeVyojAhEVfTdPW7VNj3): the domains and the metadata standard.

No web sources were needed for this list.

**Gaps to close before the freeze**

- No bank data dictionary was provided, so element names and meanings are our proposal.
- Gemini notes from earlier discussions are still not attached. They may already name critical elements.
- The canvas mentions commercial KPIs without listing them. The executive test therefore rests on the Client 360 fields.
- The exposure definition (gross, net or including undrawn limit) is not written anywhere yet.
- Legal names of sole traders are personal data, so the sensitivity scheme must decide.
- The division's classification scheme, including MNPI-WALLED, is still a draft. Listed clients' exposure may carry MNPI.
- The group structure and relationship manager sources are not identified.
