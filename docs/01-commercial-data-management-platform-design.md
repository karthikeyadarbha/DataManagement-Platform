# Commercial Data Management Platform: design for discussion

Dec 16, 2026 · @Kartheek Darbha

This paper explains the platform in plain language, gives a verdict on each idea in the Experiment Canvas, and lists the decisions we need before we build.

## 1. The big picture: what we are building

Think of the Data Node as an airport. Squads run the flights. The control plane is air traffic control and safety certification, checking each product before people rely on it.

*Diagram: Squads build the data; the control plane certifies it for everyone (Big picture: products publish, the control plane certifies, people consume)*

Read it top to bottom: products publish, the control plane checks, and people use only what is certified and labelled.

## Platform choice: open standards first, cloud services as options

Open standards at the seams, open-source tools inside, and cloud services as optional adapters. The platform must work without any cloud product. A cloud product plugs in only where the bank has access.

Google has renamed Dataplex Universal Catalog to Knowledge Catalog, and existing deployments keep working. Ask the bank's cloud team for Knowledge Catalog by name.

| Capability | Platform-agnostic choice | Optional cloud adapter |
| --- | --- | --- |
| Data contracts | ODCS YAML in Git | None needed |
| Lineage capture | OpenLineage events from Airflow, Spark, dbt and Flink | Google Cloud services' own lineage capture |
| Lineage and catalog | OpenMetadata for the local trial, provisional until a short spike against DataHub Core. No separate Marquez needed. | Knowledge Catalog |
| Data quality | Soda Core or dbt tests, run where the data sits | Knowledge Catalog quality scans |
| Access and AI policy | Rules approved in a workflow and held in the platform; Git holds approved releases; enforcement adapters apply them | Each cloud's native access controls |
| Business storefront | A small web app we build and host | None; this stays ours |
| Trial hosting | Self-hosted services on GCP, acceptable for the trial | The bank's chosen production platform |

- Dataplex or Knowledge Catalog as the foundation: not needed. Keep it as an optional adapter. Depending on it ties the trial to an access decision we do not control.
- Platform-agnostic approach: needed. The cost is that we run and patch the services ourselves, including their search, database and messaging parts.
- Self-hosting on GCP for the trial: approved as a stated decision on 16 December 2026. Review it before the move to bank premises.

**Swap test.** Run the trial on the neutral stack. Then swap in one cloud adapter and rerun the same tests. Any difference shows where the abstraction leaks. This test belongs to Stage 3.

## 2. Verdicts: needed, premature, or not needed

Each idea gets one verdict, a reason and a rough cost. Costs rank effort against each other only; the four-week trial will replace them with real figures.

| Idea in the canvas | Verdict | Why | Relative cost |
| --- | --- | --- | --- |
| Product registry with a conformance gate | Needed now | Every other control reads its contracts. Nothing can be checked without them. | Medium |
| Data contracts in ODCS, stored in Git | Needed now | Open standard, readable by Collibra in Year 2. The official site lists v3.2.0 as current; pin one version. | Low to medium |
| Git as the master for glossary and mappings | Needed, with a caveat | Git gives versioning. Business users will not edit YAML, so stewards need a form that writes to Git. | Medium |
| Catalog and lineage (OpenMetadata or DataHub, with OpenLineage) | Needed; choose one catalog | The canvas names two catalogs. Pick one in Stage 1 so we do not run both. Provisional lean: OpenMetadata, which has the lighter local stack. DataHub Core is the fallback. | Medium |
| Federated data quality (Soda Core, dbt tests) | Needed, but scoped | Start with a few critical checks per product, such as freshness and blank Tax IDs. | Medium |
| Golden Customer ID and reference data | Needed, scoped to customer | Customer identity drives Client 360. A master-data hub for every entity is premature. | High |
| Policy-as-code, masking and AI gating | Needed for restricted products | Protects bankers' views and AI use. Start with the AI-CERTIFIED check; defer the full AI command center. | Medium to high |
| Business storefront with nutrition labels | Needed, read-only first | Labels build trust fastest. One-click access requests need their own approval design. | Medium |
| Taxonomy with BIAN domains and sensitivity tiers | Needed on day one | Gives a shared vocabulary. The canvas lists two sensitivity schemes; we must merge them. | Low |
| Metadata knowledge graph | Needed for trial products only | Links assets to owners and KPIs. An enterprise-wide graph can wait. | Medium |
| Thin-slice ontology of 8 to 10 entities | Premature as a formal ontology | Use a controlled glossary with relationships first. Formal reasoning waits for a real use case. | High |
| AI assistant querying the graph at run time | Premature | Speed, cost and failure behaviour are untested. Start with certification and approved formulas. | High |
| Zero-toil automated ingestion | Needed, but overstated | Squads still write contracts. The real cost is adoption, not tooling. | Adoption effort |
| Operational and analytical parity | Needed in principle; mechanism missing | A shared ontology labels metrics but does not calculate them. We need one shared metric calculation. | Medium |
| Year-2 Collibra cutover | Migration premature; mapping needed now | Map our asset types to Collibra's communities, domains, asset types and relation types from day one. | Low now, high if skipped |
| Executive Trust Score | Premature as one number | Needs an agreed formula, weights and owner first. Show its parts alongside it. | Low to medium |
| Cloud-agnostic design | Needed, applied narrowly | Keep contracts, lineage and catalog portable. Do not abstract every service. | Medium |

No idea is rejected outright. Four are premature as proposed: the formal ontology, the run-time AI assistant, the single trust score and the Collibra migration detail. Each has a smaller version we should build now.

### Business rules: how rules enter the system

Business rules are the decisions the business makes about its data: which fields must be filled in, which figures need a second check, and who may see exposure. Stewards write them and are not programmers, so a rule enters the platform through an approval workflow in a simple form, not through a Git pull request. Git stays underneath, holding each approved release so that changes can be compared and rolled back.

Verdicts on the options, with what Collibra documents today:

| Option | Verdict | Reason | Cost (my estimate) | Collibra: does it do this? |
| --- | --- | --- | --- | --- |
| Reuse the bank’s existing workflow or service-desk tool | Check first | Matches the bank’s audit trail | Low, if it exists | Partly. Collibra’s own approval workflows could serve if Collibra is adopted |
| Catalog approvals for definitions, owners and tags | Needed | Built for this purpose; include in the spike | Low | Yes for glossary terms, through out-of-the-box approval workflows. Owners and tags not yet checked |
| Catalog approvals for access rules | Open (an earlier draft said not needed) | Catalog proposals cover metadata only, not grants | None | Partly. Protect enforces access and masking policies, but only Snowflake and Databricks are confirmed; PostgreSQL is not |
| Our own thin workflow app on Postgres | Only if no bank tool fits, and Protect cannot reach our database | Approvals, UAM and audit are real build work | Moderate to high | Partly. Collibra’s workflows cover definitions; access-rule approvals would still need building |
| Git as the approved-release store | Needed | History, diffs and rollback | Low | Partly. Collibra keeps its own audit history and loads metadata by API, but Git stays for code and tests |
| Git as the steward’s editing path | Not needed | Stewards should not need Git | None | Yes. Stewards work in Collibra’s interface, not in Git |

The Collibra column records documented capability as of 17 December 2026. Collibra’s roadmap for the bank and its licence are not yet checked.

**The workflow, step by step**

1. A steward proposes a rule in a short form: the rule in plain English, its type, its owner, the source document and clause, the version, the data it covers, and the date it takes effect.
2. The workflow sends it to the approver for that rule type (freeze item 21).
3. The approver approves, rejects or returns it. The log records who proposed it, who decided, when, and what changed.
4. An approved rule is saved as a release in Git, so it can be compared and rolled back, and the platform deploys the matching check, grant or mask.
5. Who may propose or approve comes from the bank’s identity directory through user access management (UAM) (freeze item 23). Approval rights are never granted from a spreadsheet.

**Three kinds of rule, three routes**

| Rule kind | Examples | Route | What makes it take effect |
| --- | --- | --- | --- |
| Definitions, owners and tags | A glossary term, a KPI definition, a named owner | Catalog approval | The catalog record changes |
| Quality rules | A Tax ID must not be blank; a feed must refresh by the agreed time | Steward proposes; approver signs off | The pipeline runs the check and reports the score |
| Access, masking and AI-gating rules | Only lending staff see exposure; mask the Tax ID; no AI use without certification | Workflow with UAM approval | A real grant or mask at the data source. A catalog approval alone grants or masks nothing |

**Policy documents**

The bank’s policies arrive as PDFs, Word files and spreadsheets. We do not convert every document. A rule register records each rule that comes from a document, with the clause and version it came from. Extraction effort, easiest first: Excel, then Word, then a text-based PDF, and a scanned PDF needs OCR before anything else. Extraction tools are a later drafting aid, not a trial need.

**Rule precedence**

If two policy documents disagree, no rule yet says which one prevails. The workflow holds a conflicting rule until freeze item 25 is decided.

**Trial routine and spike criteria**

The four-week trial adds one routine: a steward proposes one rule without Git, an approver approves it, and the log shows who did what. It passes if a reviewer can trace one live check back to its source clause using only the log. The Stage 2 catalog spike adds two criteria: the open-source catalog must support approval workflows for glossary terms, and it must be able to hand its metadata to Collibra later.

### Collibra fit: what it does today

Collibra is planned as the enterprise governance tool in Year 2. Points from its documentation, checked 17 December 2026:

- Access rules: Collibra Protect defines access and masking policies without code and enforces them at the source through Edge integrations. The documentation names Snowflake and Databricks as supported. PostgreSQL and Cloud SQL are not confirmed (freeze item 24).
- Quality rules: Collibra’s data quality product supports PostgreSQL. It links quality rules to policies and Critical Data Elements, and sends remediation to Jira or ServiceNow.
- Lineage: Collibra’s command-line lineage harvester reached end of life on 31 July 2026. Collibra now recommends Edge for technical lineage, so our OpenLineage plan must be checked against this.
- Audit retention: release 2025.08 added a setting that permanently deletes audit history older than a set age. Switch it on only after the retention decision (freeze item 6).
- Loading: the Import API creates or updates assets in bulk, so rules and glossary terms can move into Collibra later.
- Not yet known: the bank’s Collibra roadmap, its licence and the cost of the Year-2 rollout.

### Auto Ontology: deferred to Stage 3

Verdict: not needed for the trial, and premature for production. Test it in Stage 3 with a 1 to 2 day check. NVIDIA’s Auto Ontology is licensed under Apache 2.0. It keeps its catalog, ontology and embeddings in PostgreSQL 17 with the pgvector extension, and it needs model endpoints for reasoning, embedding and reranking, which default to NVIDIA’s hosted service.

We keep the glossary and ontology as YAML files in Git, with PostgreSQL as a store that can be rebuilt from them. Adopting Auto Ontology later then needs no rework. Cloud SQL for PostgreSQL supports pgvector, so a move to GCP is a change of runtime.

What we would not get if we do not adopt it now:

| Benefit | What we lose | How we cover it |
| --- | --- | --- |
| Draft glossary built from metadata | Stewards write every definition by hand | Catalog suggestions, with manual writing first |
| Grounded text-to-SQL with provenance | The largest loss, relevant for an AI reader at Stage 3 | Certification and approved formulas first |
| Graph view of entities | A manual map of how assets connect | The catalog’s lineage view |
| Built-in accuracy test | We must build our own | Synthetic ground-truth questions |
| Ossie interchange | Low now | Export when a need arises |

Cost estimate: medium to high. The benefit to us is not yet proven: NVIDIA’s evaluation repository compares text-to-SQL accuracy with and without the ontology, but it reports no accuracy figures.

## 3. Who benefits, and what we ask of them

Each group gets something concrete. The last column is our proposal; the canvas does not set it out.

| Group | Pain today | What they get | What we ask of them (proposal) |
| --- | --- | --- | --- |
| Bankers and relationship managers | Client views and exposure numbers differ between lending, deposits and trade systems. | One plain-English Client 360 with a named owner and a freshness label. | Read the label; report wrong data to the steward inbox. |
| Business executives | Month-end numbers arrive late, and reviews lose confidence. | One set of commercial KPIs with visible trust scores. | Approve KPI definitions and name a business owner for each. |
| Business data stewards | Spreadsheets, email chasing and stale documents. | An exception inbox, SLA escalation and a self-updating glossary. | Own their domain's definitions and close issues within the agreed time. |
| Risk, audit and compliance | Weeks of manual work to trace BCBS 239 risk figures back to mainframes. | One-click lineage export, an access audit trail and a compliance posture view. | Confirm which regulations apply and which evidence they need. |
| Product squads and enterprise AI teams | Unclear business rules, stalled AI approvals and conflicting local definitions. | BIAN contract templates, automated gates and pre-approved AI-certified datasets. | Publish a contract with every product release. |

## 4. DAMA: the 11 areas, what they mean here, and who owns them

DAMA-DMBOK groups data management into 11 knowledge areas, with data governance at the centre. Product squads run most operational work; we govern it through contracts, metadata and metrics.

| DAMA knowledge area | Plain meaning | How it shows up here | Who leads it (proposal) |
| --- | --- | --- | --- |
| Data governance (centre) | Who decides what, and how disputes are settled | Governance council, owners, stewards, policies | Data management lead, with the council |
| Data architecture | The blueprint for how data flows | BIAN mapping, product registry, control plane design | Enterprise architecture, with us |
| Data modelling and design | How data is structured | Contract schemas for each product | Product squads, reviewed by us |
| Data storage and operations | Where data lives and how it runs | Product databases and their backups | Product squads |
| Data security | Who may see what | Policy registry, masking tags, AI gating | Information security, with us |
| Data integration and interoperability | Moving data between systems | Legacy feeds, OpenLineage events | Product squads, to our standard |
| Document and content management | Managing documents and records | Glossary, policies, audit packages | Us, with stewards |
| Reference and master data | Shared codes and one view of each entity | Golden Customer ID, product taxonomy | Master-data owner, with stewards |
| Data warehousing and business intelligence | Analytical stores and reports | Executive dashboards and KPIs | BI team, with product squads |
| Metadata | Data about data | Catalog, lineage, glossary, certification status | Us, as the platform team |
| Data quality | Whether data is fit for its purpose | Quality hub, trust scores, SLA alerts | Us set the rules; owners fix the issues |

**Roles, in plain words**

- Data owner: the business executive accountable for a domain's data.
- Data steward: keeps definitions and issues current, day to day.
- Data custodian: the engineering squad that builds and runs a product.
- Governance council: settles disputes and approves standards.
- Data management lead: designs, runs and reports on the platform.

Proposed commercial domains, drawn from the canvas's own examples: Client, lending and credit exposure, deposits, treasury, trade, collateral and guarantors, and product reference. Each needs one named owner.

## 5. Metadata standard: the minimum facts each data product publishes

Every data product carries a nutrition label. Our proposal: a product without these fields should not be certified.

| Field | Plain meaning | Source |
| --- | --- | --- |
| Name and plain-English definition | What the data means, in banking words | Canvas (plain-English KPIs) |
| Business owner and steward | Who answers for it | Canvas |
| BIAN service domain | Where it sits on the shared banking map | Canvas |
| Sensitivity tier | PII, confidential or public; MNPI still to decide | Canvas, with a gap |
| Freshness and SLA | Real-time or T+1, and the promised delay | Canvas |
| Quality score and last check | How clean it is, and when it was checked | Canvas |
| Upstream lineage | Legacy sources all the way to the dashboard | Canvas |
| Certification status | CERTIFIED, AI-CERTIFIED or not certified | Canvas |
| Access policy | Who may see it, and any masking | Canvas |
| Version and change history | What changed, when, and who approved it | Proposed; the canvas implies versioning |
| Retention period | How long we keep the data | Proposed; not in the canvas |

Rule of thumb: if a field has no owner, no definition or no check, the product fails the conformance gate. This is our proposal, to be agreed in Stage 1.

## 6. Data quality and trust: what to measure, and the trust-score caution

The canvas measures completeness, accuracy and timeliness. Common dimensions in DAMA-DMBOK and most quality tools also include validity, uniqueness and consistency. We should add those three and write one rule for each critical field.

- Canvas test case: a freshness delay and a spike in blank Tax IDs should lower the score and open one ticket to a named steward.
- Caution on the trust score: one number hides which dimension failed. Show the component scores beside it.
- Before executives see the score, agree its formula, its weights and who may change them.
- Every red score links to a named rule, a named owner and an SLA clock.

## 7. Regulation and BIAN: what applies, and what we confirm first

**BIAN** is an independent, not-for-profit standards body. Its most recent release I could find is Service Landscape 14.0. We use its shared map of banking services for naming and tagging. Its working-group deliverables are published free of charge.

**BCBS 239** is the Basel Committee's set of 14 principles for risk data aggregation and risk reporting, issued in January 2013. The Committee's January 2026 newsletter says the principles were aimed first at systemically important banks, at group and subsidiary level. The text leaves extension to domestic systemically important banks (D-SIBs) to national supervisors.

Confirm these before the design freezes:

- Whether our bank is designated a G-SIB or a D-SIB, and what our regulator requires of us.
- Local rules on data retention and where data may be stored.
- Whether BCBS 239 is mandatory for us or a benchmark we choose. The audit routine is designed to it either way.

## 8. Gaps in the canvas: what it does not cover yet

The canvas is strong on architecture. These gaps are the ones that will cause trouble if left open.

- **Legacy lineage.** Many mainframe sources cannot emit lineage events on their own. The canvas needs a plan for manual or semi-automated lineage. This is the biggest risk to the audit routine.
- **Sensitivity scheme.** One part of the canvas lists PII, confidential and public; another lists PII and MNPI. We need one scheme.
- **Ownership and decision rights.** There is no council charter, and no escalation path beyond stewards.
- **Metric governance.** No rule says who approves a KPI definition or who may change one.
- **Issue resolution times.** The canvas routes breaches to stewards but sets no fix-by times or escalation levels.
- **Retention and deletion rules.** These are missing from metadata and from policy.
- **Operating model.** Nobody is named to run the platform, and the skills and support hours are not stated.
- **Scale.** 'At scale' has no numbers yet: data volumes, product count, user count and freshness needs.
- **Success measures beyond the trial.** No measure of adoption, certified share of products, or time to answer an audit request.
- **Missing input.** The Gemini notes mentioned in the request are not in the uploaded file. Paste them in and we can merge them.

## 9. Trial and decisions

**The four-week trial** keeps the canvas's five routines: product certification, semantic lineage, DQ and SLA escalation, access and AI gating, and audit readiness. We add one test of our own, which is a proposal: show three to five bankers a Client 360 label and ask them to explain it back. They pass if they can say what the figure means, who owns it, and whether to trust it.

**Trial data and hosting.** The trial runs on synthetic data only, generated from a fixed seed, with a manifest of the defects injected. Self-hosting on GCP is acceptable for the trial. Its results prove the mechanics, not readiness for real bank data. Learnings are recorded for implementation on bank premises.

**Decisions needed to freeze Stage 1**

1. One sensitivity scheme, including MNPI.
2. One catalog tool: OpenMetadata or DataHub. Provisional lean: OpenMetadata, confirmed or reversed by a 2 to 3 day spike on the same synthetic data.
3. The trust score: its owner and formula, or defer it.
4. The two or three products for the trial.
5. The governance council: members, decision rights and meeting rhythm.
6. Regulatory scope: our SIB status, and local rules on retention and data location.
7. The lineage approach for mainframe sources.

**Stages, as a proposal.** Each stage ends with a signed design; durations follow the trial.

- Stage 1: design freeze, which this paper and the decisions above feed.
- Stage 2: a 2 to 3 day catalog spike, then the four-week trial with two or three mock products.
- Stage 3: pilot with real products.
- Stage 4: scale across the division.
- Stage 5: Year-2 Collibra cutover.

### Freeze checklist

Twenty-five decisions must be signed off before Stage 1 freezes: fourteen design decisions and eleven Customer product decisions. Owners are proposed roles until the business confirms them.

| No. | Decision | What must be decided | Proposed owner (role) | Status |
| --- | --- | --- | --- | --- |
| 1 | Sensitivity scheme, one scheme including MNPI | Confirm the classes and how MNPI is handled | Information security with data management lead | Open |
| 2 | Catalog tool | Choose OpenMetadata or DataHub after the spike | Data management lead | Open |
| 3 | Trust score | Name its owner and formula, or defer it | Commercial sponsor | Open |
| 4 | Trial products | Name the two or three products | Commercial product owners | Open |
| 5 | Governance council | Members, decision rights and meeting rhythm | Commercial sponsor with data management lead | Open |
| 6 | Regulatory scope | Confirm SIB status and local rules on retention and data location | Compliance lead | Open |
| 7 | Mainframe lineage | Choose the approach for mainframe sources | Technology architecture lead | Open |
| 8 | Self-hosted catalog approval | Approve running the catalog on GCP | Information security and architecture | Open |
| 9 | Metadata classification for the move | Set the rule for classifying metadata as it moves to GCP | Data management lead with compliance | Open |
| 10 | Matching thresholds | Set the match and review thresholds | Head of commercial client data | Open |
| 11 | Survivorship order | Order the sources for each attribute | Head of commercial client data | Open |
| 12 | FX rate source | Choose the rate source for conversion | Reference data steward | Open |
| 13 | Freshness promise | Set the time by which data must be current | Data management lead | Open |
| 14 | Sensitivity classes | Confirm the class of each of the 24 elements | Information security | Open |
| 15 | Row-level security | Set which rows each reader role sees | Information security | Open |
| 16 | Catalog for the product | Same decision as item 2 | Data management lead | Open |
| 17 | Orchestrator and VM size | Choose the orchestrator and size the VM for the spike | Platform team | Open |
| 18 | Trial volumes | Confirm the synthetic volumes | Data management lead | Open |
| 19 | Reconciliation tolerance | Set the allowed difference against source totals | Finance control lead | Open |
| 20 | Certification gate | Confirm five consecutive passing loads before certification | Data management lead | Open |

Items 1 to 7 come from the decisions list above. Items 8 and 9 are not in that list yet and need confirming or dropping. Items 10 to 20 summarise the eleven decisions in the Customer product design.

Items 21 to 25 were added on 17 December 2026 from the business-rules and Collibra review.

| No. | Decision | What must be decided | Proposed owner (role) | Status |
| --- | --- | --- | --- | --- |
| 21 | Rule approval matrix | Which role approves each rule kind: definitions, quality, and access and masking | Data management lead with information security | Open |
| 22 | Workflow tool | Reuse the bank’s workflow or service-desk tool, or build a thin app | Technology architecture lead | Open |
| 23 | Identity source for roles | Which bank directory supplies the steward, approver and reader roles (UAM) | Information security | Open |
| 24 | Access-rule enforcement | Catalog approval only, Collibra Protect, or our own grants at the source; and whether Protect supports our database | Information security with data management lead | Open |
| 25 | Rule precedence | Which policy document prevails when two disagree | Compliance lead | Open |

## 10. Glossary

| Term | Plain meaning |
| --- | --- |
| Data product | A dataset or service the business uses, built and run by a product squad |
| Control plane | The governance layer that checks and watches products without running them |
| Data contract (ODCS) | A machine-readable promise about owner, meaning, schema, quality and freshness |
| Lineage (OpenLineage) | A record of where a figure came from, step by step |
| Metadata | Facts about data: owner, meaning, freshness, sensitivity |
| Catalog | A searchable index of data and its metadata |
| Data steward | The person who keeps definitions and issues current, day to day |
| Quality dimension | One way to measure fitness for use, such as completeness |
| Trust score | A summary of quality; meaningful only with an agreed formula |
| Taxonomy | An agreed set of categories, like a family tree for data |
| Knowledge graph | A map of how assets, owners and KPIs connect |
| Ontology | Formal rules for what kinds of things exist and how they relate |
| Minimum viable semantics | The smallest set of meaning rules that is useful now (canvas term) |
| BIAN | The banking industry's shared map of services |
| DAMA-DMBOK | The standard body of knowledge for data management, in 11 areas |
| BCBS 239 | Basel principles for accurate risk data and risk reporting |
| G-SIB / D-SIB | Globally / domestically systemically important bank |
| MNPI | Material non-public information: market-sensitive facts not yet published |
| Golden record | The single trusted version of an entity, such as a customer |
| Certification | Formal sign-off that a product meets the standard |

## Sources

- Open Data Contract Standard (Bitol, LF AI & Data): the official page gives v3.2.0 as current, with no release date. Checked 15 December 2026. [Bitol documentation](https://bitol-io.github.io/open-data-contract-standard/latest/home)
- BIAN Service Landscape 14.0: announced in a BIAN news release. [BIAN news](https://bian.org/news-room/bian-unveils-new-service-landscape-14-0-to-accelerate-ai-ready-banking-architecture/)
- BIAN standards assets, free of charge: [BIAN standards](https://bian.org/assets/bian-standards/)
- BCBS 239, principles for effective risk data aggregation and reporting, January 2013: [BIS](https://www.bis.org/publ/bcbs239.pdf)
- BCBS 239 implementation newsletter, 6 January 2026: [BIS](https://www.bis.org/publ/bcbs_nl36.htm)
- DAMA-DMBOK knowledge areas: the DAMA-DMBOK 2 body of knowledge. Not checked online.
- The uploaded canvas: Commercial Data Management Platform Experiment Canvas, five pages.

The BIAN and BCBS 239 facts above came from search results, not full page reads. Open those pages before the design freezes.

- Dataplex Universal Catalog and its rename to Knowledge Catalog: [Google Cloud documentation](https://docs.cloud.google.com/dataplex/docs/introduction). Rename date and access terms not yet verified.
- OpenLineage specification and integrations: [OpenLineage](https://openlineage.io/docs/).
- DataHub's OpenLineage ingestion and its limits: [DataHub documentation](https://docs.datahub.com/docs/lineage/openlineage). The limits come from a third-party summary; verify before choosing.

These came from search results, not full page reads. Open them before the design freezes.

Collibra, checked 17 December 2026 from documentation and search results, not full page reads:

- [Business Glossary, 2026.08 release](https://productresources.collibra.com/docs/collibra/2026.08/Content/BusinessGlossary/to_business-glossary.htm)
- [Simple Approval workflow configuration](https://developer.collibra.com/workflows/out-of-the-box-workflows-walk-throughs/simple-approval/simple-approval-configuration)
- [Protect: overview](https://productresources.collibra.com/docs/collibra/latest/Content/Protect/to_collibra-protect.htm). The supported-source list did not render in the pages read.
- [Protect: data protection types and column masking](https://docs.collibra.com/Content/Protect/co_data-protection-types.htm)
- [Protect for Databricks is generally available (Q4 2024 release)](https://www.collibra.com/us/en/blog/q4-2024-release-protect-for-databricks-is-now-ga)
- [Data Quality and Observability: supported data sources](https://docs.collibra.com/Content/UnifiedDataQuality/DataSources/ref_data-quality-supported-data-sources.htm)
- [Data quality product page](https://www.collibra.com/data-quality)
- [Technical lineage: supported data sources](https://productresources.collibra.com/docs/collibra/latest/Content/CollibraDataLineage/TechnicalLineage/ref_technical-lineage-supported-data-sources.htm)
- [Release 2025.08: audit history purge](https://productresources.collibra.com/docs/collibra/latest/Content/ReleaseNotes/Archive/ref_release-202508.htm)
- [Import REST API v2](https://developer.collibra.com/api/references/import)

Not yet linked: NVIDIA’s Auto Ontology README and evaluation repository, and Cloud SQL’s pgvector support. Both were read on GitHub or in search results; links to be added.
