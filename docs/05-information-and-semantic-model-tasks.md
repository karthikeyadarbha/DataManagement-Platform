# Information and semantic model tasks

Draft 1 · 18 December 2026 · Proposed, rebuilt from documents 01 to 04. Not frozen.

The numbering and wording are ours. They may differ from the task list first drafted in chat, so the bank should confirm each row before Gate A.

## In plain words

- **The information model** is the shape of the data inside each product: its tables, keys and fields. The product squads design it, we review it, and the platform records it as metadata so the catalog can show it.
- **The semantic model** is what the words mean: an approved glossary, one taxonomy, links from each term to where it is used, and one definition per KPI. Governance approves it.
- **A formal ontology** (machine-readable rules with reasoning) is premature. It waits for Stage 3 at the earliest (document 01, Annex C). A thin slice of 10 concepts, without reasoning, was brought forward on 18 December 2026 to test what it adds (`prototype/ontology/`).

Owners are roles, not people. The bank assigns names at Stage 1. A task is done when its output is approved and stored in Git or the catalog, not when a document is written.

## Information model tasks

| ID | Task | Output | Owner (role, proposed) | Verdict | Feeds |
| --- | --- | --- | --- | --- | --- |
| IM-1 | Source file formats and field lists for lending, deposits, trade and the reference extract | Per source: field names, types, key, whether a blank is allowed; file format (CSV proposed) | Source system owners; reference data steward | Needed | Column names in SPIKE-01; the production loader (interface I1) |
| IM-2 | Keys and identifiers per source | The local key of each source; where Tax ID, LEI and registration number exist (trade has no Tax ID) | Data management lead, with the source owners | Needed | Matching passes (D4); SPIKE-02 |
| IM-3 | Customer product tables | Confirmed structure and keys of golden_client, client_crosswalk, match_decision and client_360 | Head of commercial client data | Needed | Schema in SPIKE-00; the product contract |
| IM-4 | Person link for personal loans | The identifier that links a personal loan to its commercial client, and the fields a person record needs | Owner needed (not yet named) | Needed (decision D17, option B) | Matching rule for individuals; the placeholder in SPIKE-01 |
| IM-5 | Contract schema for the Customer product | ODCS YAML file: fields, types, owner, freshness promise and quality rule IDs (option A) | Product squad for the Customer product; we review | Needed | Contract registry (C10); the conformance gate |

## Semantic model tasks

| ID | Task | Output | Owner (role, proposed) | Verdict | Feeds |
| --- | --- | --- | --- | --- | --- |
| SM-1 | Approved glossary for the Customer product | Each term with its owner, status (proposed or approved) and approval history, held in the catalog | Owner needed for the glossary; approvers for each term | Needed | Catalog (C9); storefront labels |
| SM-2 | Taxonomy: BIAN anchors for the six domains | Each domain mapped to a BIAN service area, with the release confirmed (document 03 says the names must be checked against release 14.0) | Reference data steward, with the data management lead | Needed | Glossary tags; catalog |
| SM-3 | Merged sensitivity scheme, including MNPI | One scheme with its classes. It decides who may see each field | Approver to be named (Annex J item 1, open) | Needed | Access by column class (C14); storefront |
| SM-4 | Confirm the 24 proposed critical data elements | Each element confirmed or rejected against tests C1 to C6 (document 03) | Each domain owner, as listed in document 03 | Needed | Quality rules (thresholds in document 02); certification |
| SM-5 | Links to use for the trial products | For each glossary term, the fields, KPIs and reports that use it | Data management lead, with the product squad | Needed | Semantic lineage routine (document 01) |
| SM-6 | One definition per KPI, starting with exposure | One written definition and one calculation for exposure, including its as-of date, and its approval (Annex J item 26) | Approver to be named (open item 26) | Needed | Reconciliation check in SPIKE-03 and C4; BCBS 239 |

## Open gaps (not tasks yet)

- **No bank data dictionary.** Until one exists, IM-1 is our proposal, not the bank's definition (document 04, risk 4).
- **Exposure definition not written.** Part of SM-6.
- **Sensitivity scheme, including MNPI, is open.** Part of SM-3.
- **Group structure and relationship-manager sources not identified.** Needed for the client relationships domain. Not sourced in the trial.
- **Industry code list to confirm** (CDE-008 in document 03).
- **Named owners needed** for IM-4, SM-1, SM-3 and SM-6.

## Not in this document

| Item | Verdict | Why |
| --- | --- | --- |
| Formal ontology with reasoning | Premature | Glossary and taxonomy come first (document 01, Annex C) |
| Enterprise-wide knowledge graph | Not needed for the trial | Trial products only; revisit after the trial |

## How this feeds the spike

- The column names in SPIKE-01 are IM-1 proposals until IM-1 is approved.
- SPIKE-02 relies on IM-2 and IM-3. The personal loan link in SPIKE-01 is the placeholder for IM-4.
- The reconciliation check in SPIKE-03 relies on SM-6.

## Sources

Document 01, "Governance approves what words mean". Document 02, scope and sources, quality rules and the contract paragraph. Document 03, the critical data element register and the gaps. Document 04, interface I1 and risk 4.
