# Solution architecture: Data Management and Governance Platform, prototype trial

Draft 1 · 17 December 2026 · For review. Not frozen. Stage 1 freezes it, decision by decision.

## In plain words

The platform is the governance plane over the data node. It records what data exists, where it came from, how good it is, who may see it and who approved the rules. It does not build or run products. Product squads do that.

This document designs the prototype that Stage 2 will trial. The prototype runs on synthetic data, cloud-agnostic, with the Customer product as its worked example and two or three mock products. Anything beyond that is named as out of scope, with the reason.

Where a choice is still open, the document says which decision it waits on, and it uses a provisional choice so the design can be read end to end. Provisional choices are swapped only through the decision named against them.

## 1. Scope

**In scope for the prototype (Stage 2)**

- Load of three internal synthetic systems (lending, deposits, trade) and one synthetic reference extract.
- Client matching by rules, with a Golden Customer ID, a crosswalk and a steward queue.
- Published Client 360 and the Customer product's four tables.
- Quality checks on every load, scores by dimension, load-blocking rules and steward tickets.
- Catalog, glossary, owners and lineage, with lineage events from every job.
- Data contracts, certification (five consecutive passing loads), and an AI-CERTIFIED check.
- Access by column class, row-level security, and an AI gate that reads only certified products.
- A read-only storefront showing owner, freshness, quality scores and a lineage link.
- A minimal rule workflow: a form in the storefront app to propose and approve rules, a fixed list of approvers, one log table, and a job that writes approved rules to Git. Approvals are not authenticated in the trial.
- A test harness that measures the nine test-plan targets against the synthetic manifest.

**Out of scope for the prototype, with the stage that picks each up**

| Item | Why not now | Stage |
| --- | --- | --- |
| Collibra integration | Year 2, once the business is comfortable on GCP. No cutover. | 5 |
| Dataplex or Knowledge Catalog as foundation | Ties the trial to an access decision we do not control. Kept as an optional adapter. | Optional |
| Auto Ontology, and a formal ontology with reasoning | Premature; the glossary and taxonomy come first. A thin slice without reasoning was brought forward on 18 December 2026 (`prototype/ontology/`). | 3 (test only) |
| Probabilistic matching (Splink) | Rules first; the rules-based passes are enough to test the mechanics. | 3 |
| Separate policy engine service | The workflow and enforcement adapters are enough for the trial. | Revisit at 3 |
| Full rule workflow: routed approvals, reminders, escalation, real UAM with login, tamper-evident audit, retention rules, council workflow | Premature for the trial. The trial's pass test needs only the minimal log. No bank data loads until it exists. | 3 (a gate before any bank data) |
| Marquez | Not needed; OpenMetadata receives the events directly. | Not planned |
| Mainframe lineage | No mainframe source in the trial. | 3 |
| Spark and Flink lineage | No trial component uses them. Added when a product does. | When needed |
| Enterprise-wide knowledge graph | Trial products only for now. | After the trial |
| Single trust score | Premature until its formula and owner are agreed. The storefront shows six dimension scores. | Later |
| Retail clients and retail products (other than personal or home loans held by commercial clients) | Retail is out of the Customer product's scope. | Not planned for the trial |

## 2. Actors

| Actor | What they do with the platform |
| --- | --- |
| Bankers and relationship managers | Read Client 360 and its freshness label. Report wrong data to the steward inbox. |
| Credit analysts | Read Client 360 and trace a figure to its source. |
| Business executives | Read KPIs and their definitions, once KPIs are defined. |
| Business data stewards | Propose rules and terms, resolve steward queue items, close tickets. |
| Approvers (domain owners) | Approve rules, terms and KPI definitions. |
| Governance council | Settles disputes. Its membership is open (Annex J, item 5). |
| Risk and audit | Trace lineage and read the audit log. |
| AI reader | Reads certified products only. |
| Product squads | Build and run their products. They publish contracts and pass the checks. |
| Platform team | Runs the environment and the components below. |

## 3. Context

Three internal systems and one reference extract feed the platform. The platform reads their files, and it never writes back to them. Its outputs are the published tables, the catalog, the storefront, the audit log and the access decisions.

```
Lending, deposits, trade (synthetic files)   Reference extract (synthetic)
                 \                                  /
                  v                                v
          +-------------------------------------------+
          |  Data node (trial): load, standardise,    |
          |  match, publish                           |
          +-------------------------------------------+
                 ^ checks, lineage, access rules
                 |
          +-------------------------------------------+
          |  Governance plane (this design)           |
          +-------------------------------------------+
                 |             |              |
        Storefront      AI reader        Risk and audit
        (bankers)       (certified only) (lineage, log)
```

The governance plane is drawn as a layer above the data node, because it checks each step and never builds one. The ArchiMate figure `figures/02-customer-architecture-archimate.png` shows the same flow in detail.

## 4. Principles

1. **Open standards at the seams.** Contracts are ODCS YAML, lineage is OpenLineage, the catalog is one tool. Cloud services are optional adapters.
2. **Git holds approved releases.** Rules, glossary, taxonomy and contracts reach Git only after approval in the workflow. Stewards do not edit Git.
3. **The serving store can be rebuilt.** PostgreSQL holds served tables only. The landing files and Git are the record. A rebuild from them must give the same tables.
4. **Lineage on every job.** A job that runs without a lineage event fails certification.
5. **Certified inputs only.** Client 360 is built only from certified inputs, and totals reconcile to the sources.
6. **One catalog, one quality tool, one orchestrator.** No parallel tools for the same job.

## 5. Components

Each component carries a verdict and a cost. Costs rank effort against each other only.

| ID | Component | Responsibility | Provisional technology | Verdict | Cost |
| --- | --- | --- | --- | --- | --- |
| C1 | Synthetic generator | Fixed-seed files for the three systems and the reference extract, plus a manifest of true identities and planted defects | Python script | Needed. Exact measurement depends on it. | Medium |
| C2 | Landing store | Keeps each file as received, stamped with load ID and arrival time. Never edited. | File store on the VM | Needed | Low |
| C3 | Orchestrator | Schedules loads and runs dbt. Emits a lineage event per run. | Airflow (item 17) | Needed. Cron and scripts rejected: they give no lineage events per job. | Low to medium |
| C4 | Transformation | Standardises, applies match rules, builds published tables. Emits lineage. | dbt Core | Needed | Medium |
| C5 | Quality hub | Scores six dimensions per load, blocks loads on the load-blocking rules, opens steward tickets | dbt tests, a results table, ticket writer | Needed. Soda Core not needed: a second quality tool duplicates dbt tests. | Medium |
| C6 | Master data hub | Four rule-based match passes, Golden Customer ID, crosswalk, match decision log, steward queue | dbt SQL in C4 | Needed. Probabilistic matching not needed for the trial. | Medium |
| C7 | Serving store | Golden, crosswalk, decision and published tables, plus quality results. Rebuildable. | PostgreSQL | Needed | Low |
| C8 | Lineage store | Raw OpenLineage events, kept for replay | Table in PostgreSQL | Needed | Low |
| C9 | Catalog | Assets, owners, glossary, lineage view, approvals for terms | OpenMetadata (provisional); DataHub Core fallback after the spike | Needed. One catalog only. | Medium |
| C10 | Contract registry | Checks each contract file (owner, fields, freshness, rule IDs) on commit. The product registry marks a product certified only when its contract passes. | ODCS YAML in Git, validator in CI | Needed. Contract content decided: option A. | Low to medium |
| C11 | Glossary and taxonomy | Terms, BIAN anchors, sensitivity classes, as YAML in Git, loaded into C9 | YAML | Needed | Low |
| C12 | Rule workflow | Steward proposes, approver signs, council settles disputes, log records who did what. Approved releases written to Git. | Trial: minimal form in the storefront app, fixed approver list, one log table. Stage 3: full workflow tool (see D5). | Needed. Minimal version now; full version premature for the trial. A separate policy engine not needed. | Minimal: low to medium. Full: medium to high. |
| C13 | Certification | Checks the five conditions and sets the certified flag per product per load, including AI-CERTIFIED | Service inside C4 and C5 | Needed | Medium |
| C14 | Access and AI gate | Masks by column class and the Tax ID column rule, applies row-level security, lets the AI role read certified products only | PostgreSQL roles and views, with enforcement adapters | Needed | Medium |
| C15 | Storefront | Product list, Client 360 page with owner, freshness, six scores, certified status and lineage link | Small web app we build and host | Needed for the trace and banker tests. Not a product UI. | Medium |
| C16 | Audit log | Append-only record of approvals, steward decisions and access grants | Table in PostgreSQL | Needed | Low |
| C17 | Test harness | Runs the nine test-plan measures against the manifest | Python and SQL | Needed | Medium |

## 6. Data flow

1. **Arrive.** C1 (in the trial) or the source drops a file into C2. The file is stamped with its load ID.
2. **Check arrival.** C3 checks the file is on time. A late file raises an alert, and the storefront marks the data stale.
3. **Standardise.** C4 cleans names and codes and keeps amounts in source currency. C5 runs completeness and validity checks.
4. **Match.** C6 runs four passes, writes each decision to the decision log, and sends doubtful pairs to the steward queue.
5. **Publish.** C4 builds `golden_client`, `client_crosswalk`, `match_decision` and `client_360`. C5 runs reconciliation and consistency. A load-blocking failure stops publish.
6. **Record.** Every job emits an OpenLineage event to C8. C9 ingests them.
7. **Certify.** C13 checks the five conditions. C14 updates who may read the product.
8. **Show.** C15 and the AI reader read only through C14.

Governance runs alongside: a rule change goes through C12, then into Git, then into C5 on the next load.

## 7. Interfaces

| ID | From | To | Carries | Format (provisional) |
| --- | --- | --- | --- | --- |
| I1 | Source systems or C1 | C2 | Daily files per source | Agreed per source (IM-1); CSV proposed |
| I2 | C3 | C4 | Run commands and parameters | dbt CLI |
| I3 | C3 and C4 | C8 | Lineage events per job and per model | OpenLineage JSON over HTTP |
| I4 | C8 | C9 | Lineage and asset metadata | OpenMetadata ingestion |
| I5 | Git (contracts, glossary, taxonomy) | C9 and C10 | Approved definitions | YAML |
| I6 | C5 | C12 | Steward tickets from failed rules | Workflow API |
| I7 | C12 | Git | Approved rule releases | YAML commit |
| I8 | C7 via C14 | C15 | Read-only queries | SQL views |
| I9 | C7 via C14 | AI reader | Certified products only | SQL views with the AI role |
| I10 | C9 | Collibra (Year 2) | Metadata and approvals exchange | Not designed yet; no cutover |

## 8. Deployment (prototype)

- **One environment, one VM for the trial.** Size is item 17. Components C2, C3, C4, C7, C8, C9, C15 and C16 run as containers on it. The file store, PostgreSQL and the catalog keep their data on the VM's disk.
- **Nothing cloud-specific.** Every component runs on any cloud or on premises. The trial does not depend on a managed cloud service.
- **Backups.** PostgreSQL is backed up so restores are fast. Correctness does not depend on the backup, because the tables can be rebuilt from landing files and Git.
- **Source of truth.** Landing files, Git and the lineage events. The serving store is derived from them.
- **Stage 2b (GCP).** The move replaces the file store with cloud object storage and the VM with cloud compute. Each replacement is an adapter. The swap test runs the same tests before and after each adapter.

**Swap test points:** the file store, the compute host, the identity source and any managed database. A failed test after a swap shows where the design leaks.

## 9. Security and access

**Roles (proposal).** Analyst, relationship manager, credit analyst, executive, steward, approver, audit, AI reader, platform admin.

**Column classes (from document 02).**

| Class | Examples | Who reads it | Other roles see |
| --- | --- | --- | --- |
| CONFIDENTIAL-COMM, with the Tax ID rule | Tax ID | Stewards and audit | Last four characters |
| CONFIDENTIAL-COMM | Legal name, exposure, balances | Relationship managers, credit analysts, executives | Not visible |
| INTERNAL | Country, segment, status | All trial roles | Full value |

Tax ID is masked by a rule on the column, not by its class. The class names are those of the division charter (CPB-DG-STD-001, a draft). The data contract currently classes country and status CONFIDENTIAL-COMM, so which class applies to those two is still open.

**Row-level security.** Rules by reader role are open (item 15).

**AI gate.** The AI role reads only products with a certified flag. An uncertified product is not visible to it, not merely masked.

**Identity.** The trial needs one identity source for the roles above. The choice is open (D9).

**Sensitivity.** The merged scheme, including MNPI, is open (item 1). Until it is signed, the storefront uses only the two classes above, with the Tax ID rule.

**Secrets.** Synthetic data only, so the trial holds no real credentials. The rule still applies: no secret in Git, and secrets are passed by environment variables.

## 10. Non-functional targets

| Target | Value | Status |
| --- | --- | --- |
| Source files land by | 06:00 local, T+1 (proposal from document 02) | Proposal |
| Reconciliation | Exact to the cent | Proposal |
| Time to trace one figure | Under 2 minutes | Test-plan target |
| Rebuild serving store from landing and Git | Same tables; duration to be measured in the trial | To measure |
| Trial volumes | Item 18 | Open |
| Availability | Business hours during the trial; no 24-hour requirement | Proposal |
| Audit log retention | Open | Open |

## 11. Traceability to the test plan

| Test-plan measure (target) | Components that make it pass | Checked by |
| --- | --- | --- |
| False merges: zero | C6, C1 manifest | C17 |
| Planted duplicates found: 90% or more | C6 | C17 |
| Steward queue: 5% or fewer | C6, C5 | C17 |
| Reconciliation: exact on every load | C4, C5 (load block) | C17 |
| Late file: caught in the same cycle; storefront stale | C2, C3, C5, C15 | C17 |
| Blank Tax ID spike: score falls, one ticket | C5, C12 | C17 |
| Lineage coverage: every job and column traced | C3, C4, C8, C9 | Lineage walk in C17 |
| Time to trace one figure: under 2 minutes | C9, C15 | Timed by a tester |
| Access: masked Tax ID, AI sees no uncertified product | C14 | Queries as each role, in C17 |

## 12. Decisions

Each row is a decision the architecture depends on. The provisional choice is what the design assumes until the decision is signed.

| ID | Decision | Provisional choice | Verdict | Waits on | Cost of changing later |
| --- | --- | --- | --- | --- | --- |
| D1 | Orchestrator and VM size | Airflow, one VM | Needed | Item 17 | Low |
| D2 | Catalog tool | OpenMetadata | Needed; spike decides | Item 2 (2 to 3 day spike) | Medium |
| D3 | Quality tool | dbt tests | Needed | None | Low |
| D4 | Matching approach | Four rule-based passes | Needed | Items 10, 11 | Medium |
| D5 | Rule workflow tool | Split. Now: minimal workflow in the storefront app (proposal form, fixed approvers, one log table, job that writes approved rules to Git). Stage 3: full workflow tool (routed approvals, UAM with login, tamper-evident audit, council workflow). | Needed in two parts; full version premature for the trial | Item 5 (approvers and council); full tool choice at Stage 3 | Minimal: low to medium. Full: medium to high. |
| D6 | Contract content and location | Decided, option A: contract YAML holds fields, owner, freshness and rule IDs; rule text and thresholds in the workflow; approved releases written to Git | Needed | None | Medium |
| D7 | Landing storage | File store on the VM | Needed; becomes object storage at 2b | None | Low |
| D8 | Serving store | PostgreSQL, rebuildable | Needed | None | Medium |
| D9 | Identity source | Open | Needed | Trial team decision | Medium |
| D10 | Row-level security rules | Open | Needed | Item 15 | Low |
| D11 | Sensitivity scheme | Open | Needed | Item 1 | Medium |
| D12 | FX rate source | Open | Needed | Item 12 | Low |
| D13 | Survivorship order | Open | Needed | Item 11 | Low |
| D14 | Storefront framework | Open; small web app | Needed | None | Low |
| D15 | Trial volumes | Open | Needed | Item 18 | Low |
| D16 | Certification gate | Five consecutive passing loads | Needed | Item 20 | Low |
| D17 | Personal and home loans of commercial clients | Option B, decided 18 December 2026: included as exposure lines marked personal, under the same client ID; no retail model | Needed | Data owners confirm the linking identifier (the trial assumes Tax ID); a matching rule for individuals is to be designed | Medium |

## 13. Risks

1. **The trial proves mechanics only.** It runs on synthetic data, so results must not be read as readiness for real bank data.
2. **The rule workflow is split (D5).** The trial's routine and pass test need a minimal workflow now. The full tool waits for Stage 3, and no bank data loads before it exists. Stewards never edit Git, so the minimal form must suit non-technical stewards.
3. **Capacity.** One builder with AI assistance is a constraint. The trial length depends on the hours available.
4. **Synthetic formats may hide real ones.** Real source files will differ. IM-1 is our proposal, not the bank's data dictionary.
5. **Catalog choice may change.** The spike may reverse D2. Keep C9 behind its ingestion interface so the swap stays small.
6. **Self-hosting burden.** We run and patch the open-source services ourselves, as the platform table records.
7. **Owners are proposed roles.** Several decisions need a named person before they can be signed.

## 14. Stage gates for this architecture

| Gate | When | Passes when |
| --- | --- | --- |
| A | End of Stage 1 | This draft is reviewed; D1 to D16 are signed or deferred with a stated reason |
| B | End of the catalog spike (Stage 2a) | D2 is decided with spike results recorded |
| C | End of the four-week trial (Stage 2) | The nine test-plan measures are reported against their targets, and the report states that trial approvals are not authenticated |
| D | After the GCP move (Stage 2b) | Swap-test differences are logged and each one is accepted or fixed |
| E | Before Stage 3 (real products) | The full rule workflow with UAM and login is in place. No bank data loads before this gate passes. |

## 15. Build effort (estimate, not measured)

One builder full-time with AI help. Figures are working days, counted up to the start of the four-week trial. They are an estimate, not a measured figure.

| Work package | Effort | When |
| --- | --- | --- |
| WP7, minimal rule workflow (proposal form, approver list, log table, job that writes approved rules to Git) | 4 to 6 days | Before the trial |
| WP7, full rule workflow (routed approvals, UAM with login, tamper-evident audit, council workflow) | 8 to 12 days | Stage 3, and a gate before any bank data |
| All other work packages | 59 to 91 days | Before the trial |

Total before the trial: 63 to 97 working days. That is about 3 to 4.5 months full-time, or about 6 to 9 months at half-time. The earlier total of 67 to 103 days included the full workflow.

## 16. Next steps after review

1. Agree or amend the component list and the decisions in sections 5 and 12.
2. Draw the container view in sketchdraw.io and ArchiMate, from the agreed list only.
3. Write one implementation brief per work package (WP0 to WP10 in the plan), in the agreed shape, split into separate files.
4. Publish this document to Claude Docs once it is frozen at Gate A.
5. Name the approvers and council members for the minimal workflow (item 5) before Gate A.
