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

Names come from the [BIAN v10.0 value chain view](https://bian.org/servicelandscape-10-0-0/views/view_51974.html), read from a search snippet and not yet opened. The [BIAN Service Landscape page](https://bian.org/deliverables/service-landscape/), opened on 16 December 2026, shows release 14.0 but names no Party, Loan or Deposit domain. Confirm the names against 14.0 before the design freezes.

## Criteria: what makes an element critical

An element is critical when a wrong value would fail at least one test below. The business applies these tests; we only propose the answers.

| Test | Question to ask | Example in this product | Effect |
| --- | --- | --- | --- |
| C1 Regulatory | Does it feed a risk, capital or regulatory return? | Exposure and its as-of date, for BCBS 239 risk numbers | Makes it critical |
| C2 Decision | Does it drive a credit, pricing, onboarding or sanctions decision? | Country of incorporation, for sanctions checks | Makes it critical |
| C3 Link | Does it join records, or set who the client is? | Golden Customer ID and parent client | Makes it critical |
| C4 Executive | Does it appear in a number that executives review? | Total exposure in the month-end pack | Makes it critical |
| C5 Protected | Is it personal or confidential? | Tax ID | Sets masking; does not make it critical |
| C6 AI | Does an AI use case read it? | Any field the AI reader sees | Sets certification; does not make it critical |

Two rules keep the list short:

- An element passes when it meets at least one of C1 to C4. Each domain owner confirms the result.
- Elements that fail every test stay in the catalog with normal controls. Examples are the BIAN service tag, the product type on a trade, and free-text notes.

The register below applies these tests to the Customer product.

## Critical data elements: 24 proposed, by domain

We propose 24 critical data elements across six domains and governance. Confidential is the default for client data. Tax ID is the only PII element here, and FX rates are public.

### Client identity: 9 elements

| ID | Critical data element | Plain meaning | Tests met | Sensitivity | Quality rule |
| --- | --- | --- | --- | --- | --- |
| CDE-01 | Golden Customer ID | The one ID for each client across our systems | C3 | Confidential | One active ID per country and Tax ID |
| CDE-02 | Legal name | The registered name of the client | C1, C2, C4 | Confidential | Same across sources, or survivorship order applied |
| CDE-03 | Tax ID | The national tax number of the client | C2 | PII | Completeness under 2%; valid for the country |
| CDE-04 | Country of incorporation | Where the client is registered | C1, C2 | Confidential | On the ISO country list; same across sources |
| CDE-05 | Registration number | The official company registry number | C3 | Confidential | Present for registered clients; unique per country |
| CDE-06 | LEI | The global company code, where the client holds one | C1, C3 | Confidential | Valid check digits; present where held |
| CDE-07 | Client status | Active, merged or closed | C3 | Confidential | One active record per client |
| CDE-08 | Industry code | The sector the client works in | C1 | Confidential | On the agreed code list (list to confirm) |
| CDE-09 | Commercial segment | The coverage segment shown in executive reports | C4 | Confidential | One value per client |

### Client relationships: 2 elements

| ID | Critical data element | Plain meaning | Tests met | Sensitivity | Quality rule |
| --- | --- | --- | --- | --- | --- |
| CDE-10 | Parent client | The group parent of the client | C1, C3 | Confidential | No loops; one parent per client |
| CDE-11 | Relationship manager | The person who covers the client | C2 | Confidential | Every active client has one |

### Lending and credit: 6 elements

| ID | Critical data element | Plain meaning | Tests met | Sensitivity | Quality rule |
| --- | --- | --- | --- | --- | --- |
| CDE-12 | Outstanding loan balance | What the client owes us | C1, C4 | Confidential | Reconciles to the lending total |
| CDE-13 | Credit limit | The largest approved exposure | C1, C2 | Confidential | Reconciles to the lending total |
| CDE-14 | Days past due | How late the payments are | C1, C2 | Confidential | Whole number, zero or more; reconciles |
| CDE-15 | Internal risk grade | Our rating of the client's credit risk | C2 | Confidential | On the agreed grade scale; changes dated |
| CDE-16 | Exposure currency | The currency of the lending figures | C1 | Confidential | On the ISO currency list |
| CDE-17 | Exposure as-of date | The date the lending figures describe | C1 | Confidential | Present; never later than the load date |

### Deposits: 2 elements

| ID | Critical data element | Plain meaning | Tests met | Sensitivity | Quality rule |
| --- | --- | --- | --- | --- | --- |
| CDE-18 | Deposit balance | What the client holds with us, in its currency | C1, C4 | Confidential | Reconciles to the deposit total |
| CDE-19 | Deposit as-of date | The date the deposit figures describe | C4 | Confidential | Present; never later than the load date |

### Trade and counterparties: 2 elements

| ID | Critical data element | Plain meaning | Tests met | Sensitivity | Quality rule |
| --- | --- | --- | --- | --- | --- |
| CDE-20 | Trade exposure | Exposure from trades and guarantees | C1 | Confidential | Reconciles to the trade total |
| CDE-21 | Counterparty link | Which client each trade belongs to | C3 | Confidential | Every trade matched, or in the steward queue |

### Reference and classification: 1 element

| ID | Critical data element | Plain meaning | Tests met | Sensitivity | Quality rule |
| --- | --- | --- | --- | --- | --- |
| CDE-22 | FX rate used for conversion | The rate that turns other currencies into the reporting currency | C1 | Public | One rate per currency per date |

### Governance metadata: 2 elements

| ID | Critical data element | Plain meaning | Tests met | Sensitivity | Quality rule |
| --- | --- | --- | --- | --- | --- |
| CDE-23 | Certification status | Whether a product is certified, and for AI | C2 | Confidential | Only certified products feed AI readers |
| CDE-24 | Data as-of time | When the published profile was last refreshed | C4 | Confidential | Shown on every page; timeliness rule applies |

The Executive Trust Score is a combined measure, not a data element, so it is not listed. It waits until its formula is agreed.

### BIAN anchor for each CDE

Nineteen of the 24 elements have a BIAN object or service domain. Five have none: industry code, trade exposure, FX rate, certification status and data as-of time.

| ID | Critical data element | BIAN anchor | Fit | Code list or standard |
| --- | --- | --- | --- | --- |
| CDE-01 | Golden Customer ID | Party object | Partial | Our own key |
| CDE-02 | Legal name | Party object | Strong | None |
| CDE-03 | Tax ID | Party object | Strong | Tax number format by country |
| CDE-04 | Country of incorporation | Party object | Strong | ISO country list |
| CDE-05 | Registration number | Party object | Strong | National company registry |
| CDE-06 | LEI | Party object | Strong | LEI standard |
| CDE-07 | Client status | Party object | Strong | Our status list |
| CDE-08 | Industry code | None found | None found | Agreed sector code list, to choose |
| CDE-09 | Commercial segment | Customer Relationship Management | Partial | Bank’s own segment list |
| CDE-10 | Parent client | Party object | Partial | No group hierarchy found |
| CDE-11 | Relationship manager | Customer Relationship Management | Strong | Staff ID |
| CDE-12 | Outstanding loan balance | Loan | Strong | ISO currency list |
| CDE-13 | Credit limit | Facility object | Strong | ISO currency list |
| CDE-14 | Days past due | Loan | Strong | Whole number |
| CDE-15 | Internal risk grade | Customer Credit Rating | Strong | Agreed grade scale |
| CDE-16 | Exposure currency | Facility object | Strong | ISO currency list |
| CDE-17 | Exposure as-of date | Loan | Strong | Calendar date |
| CDE-18 | Deposit balance | Savings Account; Term Deposit | Strong | ISO currency list |
| CDE-19 | Deposit as-of date | Savings Account; Term Deposit | Strong | Calendar date |
| CDE-20 | Trade exposure | None found | None found | ISO currency list; trade search still open |
| CDE-21 | Counterparty link | Party object | Partial | No counterparty domain found |
| CDE-22 | FX rate used for conversion | None found | None found | ISO currency list; rate source to choose |
| CDE-23 | Certification status | Not BIAN | Not BIAN | Platform rule |
| CDE-24 | Data as-of time | Not BIAN | Not BIAN | Platform rule |

The BIAN pages checked give object and service names, not a field-level list. The element list therefore still comes from the business and the source systems.

## Business decisions: a checklist for each domain owner

Each owner works through their tasks before the Stage 1 freeze. Record each answer as a comment on this doc.

**Client identity owner**

- [ ] Confirm CDE-01 to CDE-09, and add any element the business uses that is missing.
- [ ] Confirm the survivorship order for legal name, with the reference extract first (proposal).
- [ ] Choose the industry code list for CDE-08.
- [ ] Decide whether a sole trader's legal name counts as PII.

**Client relationships owner**

- [ ] Name the source of group structures; the trial does not have one yet.
- [ ] Name the source of relationship manager coverage for CDE-11; the trial does not have one yet.

**Lending and credit owner**

- [ ] Define exposure for Client 360: gross balance, net of provisions, or including undrawn limit.
- [ ] Confirm CDE-12 to CDE-17, and who may see the internal risk grade (CDE-15).
- [ ] Confirm whether days past due (CDE-14) shows to relationship managers or to credit only.

**Deposits owner**

- [ ] Define the deposit balance: whether term deposits and accrued interest count.

**Trade owner**

- [ ] Define trade exposure (CDE-20) and the rule that links a trade to a client (CDE-21).

**Reference data steward**

- [ ] Choose the FX rate source and the date convention for CDE-22.
- [ ] Confirm the country, currency and industry code lists.

**Data management lead**

- [ ] Agree the sensitivity scheme, including MNPI, before any tag is applied.
- [ ] Confirm the six tests in the criteria section.
- [ ] Name one steward for each domain, so every critical element has a person to call.

## Sources and gaps: where the list came from and what is missing

The list draws on three inputs: the Experiment Canvas for business terms and stakeholder needs, the Customer product technical design for fields and trial sources, and the synthetic trial data. The canvas names business terms such as Client 360, exposure and Golden Customer ID, but it does not list data elements. The register is therefore our proposal.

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
- The sensitivity scheme, including MNPI, is still open. Listed clients' exposure may carry MNPI.
- The group structure and relationship manager sources are not identified.
