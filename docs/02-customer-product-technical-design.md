# Customer product: what data management and governance needs from it

Dec 16, 2026 · @Kartheek Darbha

This paper keeps only the rules that data management and governance rely on: identity, quality, certification, access, lineage and the decisions behind them. The product squad designs and builds the pipeline, the SQL and the tools. The governance plane sets these rules and checks them.

## In plain words: what the Customer product is

The Customer product gives each commercial client one ID and one trusted profile across our systems. A relationship manager opens one page and sees who the client is, what we lend, what they hold on deposit, and whether the numbers can be trusted.

Our lending, deposit and trade systems each know the client by a different local number. The Golden Customer ID is the one number that ties them together.

- **Who uses it:** relationship managers, credit analysts and business executives. Stewards keep names and rules right.
- **Why it is a product:** it has a named owner, a written promise of its contents (a data contract), a freshness label, a quality score and a certification status.
- **What it is not, for now:** a master-data hub for every entity in the bank, or a live feed. The trial covers one product, on synthetic data.

## Scope and sources

The first version covers commercial clients only, using three internal systems and one reference extract. A commercial client's personal or home loan is included as an exposure line marked personal, under the same client ID (decision of 18 December 2026, option B). Retail clients and retail products stay out of scope. All data is synthetic, so we know every true match and every planted error in advance.

| Source | What it holds | What matters for the customer key |
| --- | --- | --- |
| Lending system | Loans, limits, outstanding balances | Exposure figures; names as bankers typed them |
| Deposit system | Current and term accounts, balances | Deposit totals; names may differ from lending |
| Trade system | Trade and guarantee records | Counterparty names, often missing identifiers |
| Reference extract (synthetic) | Legal name, country, LEI, registration number | Strongest identifiers; stands in for a company registry feed |

Proposed trial size: 20,000 golden clients and about 45,000 source records, with duplicates included on purpose. Stage 1 confirms the numbers.

Each synthetic dataset ships with a manifest of the defects planted in it: duplicate clients, blank Tax IDs, late files, conflicting countries and name variants such as "Ltd" and "Limited".

Open questions: whether the bank has a registry feed we can use instead of the synthetic extract, and which identifier links a personal loan to its commercial client. The trial assumes the client's Tax ID, and the data owners must confirm or replace it. Out of scope for the trial: live onboarding feeds, retail clients (other than the personal loans of commercial clients) and any real bank data.

## Identity: how records become one client

Four matching passes run in order. The first pass that fits decides, and every decision is written to the match record, so nothing is lost.

| Pass | Test | If it fits | If it does not |
| --- | --- | --- | --- |
| 1. LEI | Same LEI in two records | Auto-match | Go to pass 2 |
| 2. Tax ID | Same country and same Tax ID, valid format | Auto-match | Go to pass 3 |
| 3. Registration | Same country and registration number, names alike after cleaning | Auto-match | Go to pass 4 |
| 4. Close name | Names alike after cleaning, same country and postcode | Steward queue | New golden client |

Three rules hold for every pass:

- A name alone never merges two clients.
- Cleaning removes legal suffixes and punctuation, so "Ltd" and "Limited" compare equal.
- Every auto-match is reversible. A steward reversal closes the crosswalk rows and issues fresh golden IDs where needed.

When sources disagree, a priority list per attribute decides the published value. Proposal for legal name: reference extract first, then lending, deposits and trade. The list is held in the approval workflow with UAM, and any change needs steward approval. Ties go to the most recent load.

The pass 4 thresholds and the steward band are proposals. Stage 2 sets them against the synthetic ground truth, where the true identity of every record is known.

## Published data: four tables, one client view

| Table | Purpose | Governance rule |
| --- | --- | --- |
| `golden_client` | One row per real-world client | Status is active, merged or closed; a merged client points to the surviving ID |
| `client_crosswalk` | Maps each source record to one golden ID | One current row per source record; closed rows stay for audit |
| `match_decision` | Records each pair the rules considered | Decision is auto_match, steward_match, steward_reject or no_match; nothing is deleted |
| `client_360` (published) | What bankers read | Built only from certified inputs; totals reconcile to the sources |

Each `match_decision` row also records the rule used, the score, who decided and when, so every steward match traces to a named person.

Every row keeps its history, so a wrong merge can be reversed without losing the trail. Every row carries its load ID and load time, so any figure traces to the one load that produced it. Amounts keep their source currency. One agreed rate table converts them; the rate source is an open decision (Annex J).

The LEI is the global 20-character company code. Country codes use the two-letter ISO list. Tax IDs are masked, as set out under access. The full field list lives in the product's data contract.

## Quality checks and certification: what must pass before anyone relies on it

Checks are rules run on every load. Each rule names its dimension, its threshold and its owner. Changes to rules go through the approval workflow with user access management (UAM), not through Git approvals, so stewards who are not technical can make them. Thresholds are proposals for Stage 1.

| Dimension | Rule for the customer product | Proposed threshold | On failure |
| --- | --- | --- | --- |
| Completeness | Tax ID present on each active client | Blank rate under 2% per source | Score falls; steward ticket above threshold |
| Validity | Tax ID matches its country format; country code is on the ISO list | 99.5% of rows pass | Score falls; steward ticket |
| Uniqueness | One active golden client per country and Tax ID | Zero duplicates | Load blocked |
| Consistency | Same client has the same country in every source | 98% agreement | Steward ticket |
| Reconciliation | client\_360 exposure equals the source total, personal loans included | Exact, to the cent | Load blocked |
| Timeliness | Each source file lands by the agreed time | By 06:00 local, T+1 (proposal) | Alert; storefront shows the data as stale |

Reconciliation is our check for accuracy: it proves the published numbers match their sources. The canvas test case runs on this table. A late file and a spike in blank Tax IDs lower the score and open one ticket to the named steward.

The storefront shows all six dimension scores side by side. A single combined score waits until its formula and weights are agreed.

A product is certified only when all of these hold:

1. A valid contract, with a named owner and a definition for every field.
2. Every critical rule passes for an agreed number of consecutive loads (proposal: five).
3. Lineage events exist for every job that touches the product.
4. Every column carries a sensitivity tag.
5. An access policy is in place and matches the approved record.

AI-CERTIFIED adds a named AI use case and a named reviewer. Proposal: a failing critical rule removes certification on the next load, so the storefront and AI reader update without a manual step.

## Access and masking: who sees what

Access follows the class of each column, not the table it sits in. Tax ID has one rule of its own, on top of its class: it stays masked for everyone outside the steward and audit roles.

| Column class | Examples | Who reads it in the trial | Shown to other roles |
| --- | --- | --- | --- |
| CONFIDENTIAL-COMM, with the Tax ID rule | Tax ID | Stewards and the audit role | Last four characters only |
| CONFIDENTIAL-COMM | Legal name, exposure, balances | Relationship managers, credit analysts, executives | Not visible |
| INTERNAL | Country, segment, status | All trial roles | Full value |

The class names are those of the division charter (CPB-DG-STD-001, a draft). The data contract currently classes country and status CONFIDENTIAL-COMM, so which class applies to those two is still open.

How the trial enforces this:

- Masked views show the last four characters of a Tax ID to every role that is not a steward or auditor.
- Row-level security for relationship managers is one test, scoped to two managers. The bank's book-of-business mapping is not in the synthetic data, so the test uses a made-up mapping.
- Grants cannot be generated through Git. Access rules are requested and approved through a workflow with user access management (UAM), and the approved grants are applied to the database. Git is not in the approval path. A daily drift check compares the live grants with the approved record.

AI gating works at query time. The AI reader sees only published views of AI-CERTIFIED products. A product that loses certification drops out of AI reads at once.

Every read through the storefront API and AI reader writes an access log row: who, which product, which certification version and when. Database-level audit is a later step. The trial relies on the API access log.

## Lineage and the trail for one figure

Each product has one contract file in Git, and every job reports its own lineage. The catalog only displays what Git and the jobs provide. The contract is an ODCS YAML file, pinned to version 3.2.0 of the standard. It lists fields, types, owner, freshness promise and the ID of each quality rule. Rule text and thresholds sit in the approval workflow, not in the file. The workflow writes each approved release to Git, and the conformance gate checks the file before any release.

The trail for one figure runs back from the screen to the source:

1. The storefront shows the figure with its load date and certification version.
2. client\_360 is the model that produced the figure, and its lineage event names the inputs.
3. The matching tables, golden\_client and client\_crosswalk, feed that model.
4. The standardised tables feed the matching step, and the scheduler records each run.
5. A loader job fills the landing table and emits an event that names the legacy extract as its input.
6. The legacy extract is the mainframe file itself, listed in the source register.

Four parts make this work in the trial:

- **Transformation runs** report their lineage events, and their data tests are reported as quality assertions ([OpenLineage dbt guide](https://openlineage.io/docs/integrations/dbt)).
- **Scheduled jobs** report theirs through the Airflow provider ([Airflow guide](https://airflow.apache.org/docs/apache-airflow-providers-openlineage/stable/guides/structure.html)).
- **Legacy feeds.** The loader emits the event itself, naming the legacy system as input. This is the semi-automated approach the canvas lacks, and it addresses the biggest audit risk.
- **Column lineage.** The OpenLineage dbt guide says column lineage appears only when a parsing setting is on, but does not say how to switch it on. We test it on ten key fields. Where automatic parsing fails, a mapping file in Git fills the gap, and the storefront marks which fields used it.

The catalog, OpenMetadata in the trial and provisional until the spike, receives tables, owners and glossary terms from Git, then the lineage events. It can be rebuilt from Git, so losing it loses no rules. Raw lineage events are also kept in a Postgres table, so lineage can be replayed if the catalog is lost or changed.

## Verdicts on governance choices

Each choice gets one verdict, a reason and a rough cost. The full set of technical verdicts is in Part A of the design paper.

| Choice | Verdict | Why | Relative cost |
| --- | --- | --- | --- |
| Golden ID with history | Needed | Makes merges reversible and audit-ready | Low |
| Full master-data hub product | Not needed | The golden ID is scoped to clients; the crosswalk is enough | High |
| Reconciliation check | Needed | Cheapest check with the highest audit value | Low |
| Loader-emitted lineage for legacy feeds | Needed | Closes the biggest gap in the canvas | Low to medium |
| AI-CERTIFIED check at query time | Needed | Keeps uncertified data away from AI use; small to build | Low |
| Access request and approval workflow with UAM | Needed | Grants cannot be generated through Git, and stewards may not be technical, so approvals need a workflow | Medium |
| Separate policy engine service | Not needed for trial | The approval workflow and UAM cover the trial; revisit at Stage 3 | Medium |
| Combined trust score | Premature | Needs an agreed formula and weights; show dimensions instead | Low to medium |
| Full AI command centre | Premature | Speed, cost and failure behaviour are untested | High |

## Trial test plan: how governance will know it works

The generator knows the true identity of every record, so matching accuracy is measured exactly, not estimated. A fixed seed gives the same data on every run, so results compare week to week. Each planted defect appears at a known rate, so a missed defect is a measured miss.

| Measure | Target (proposal) | How it is checked |
| --- | --- | --- |
| False merges: two different clients joined | Zero | Crosswalk compared with the manifest's true identities |
| Planted duplicates found by auto-match | 90% or more | Same comparison, counted as recall |
| Steward queue | 5% of candidates or fewer | Count of pass 4 outcomes |
| Reconciliation | Exact on every load | Source totals against client\_360 |
| Late file | Caught in the same load cycle; storefront shows stale | Late file injected from the manifest |
| Blank Tax ID spike | Score falls and one ticket opens | Spike injected at a known rate |
| Lineage coverage | Every job emits events; every published column traces to a source | Walk the lineage graph from each column |
| Time to trace one figure | Under 2 minutes | Timed in the storefront by a tester |
| Access | Analyst sees masked Tax IDs; AI role sees no uncertified product | Queries run as each role |

Stage 1 agrees these targets. Stage 2 measures the trial against them.

## Decisions the governance owns

Annex J of the design paper lists the eleven customer decisions as items 10 to 20. Item 17 (orchestrator and VM size) belongs to the platform team, and item 18 (trial volumes) to the trial plan. The other nine are governance decisions: matching thresholds (10), survivorship order (11), exchange-rate source (12), freshness promise (13), sensitivity classes (14), row-level security (15), catalog choice (16, the same as item 2), reconciliation tolerance (19) and the certification gate (20).

### Sources

- [Open Data Contract Standard, Bitol documentation](https://bitol-io.github.io/open-data-contract-standard/latest/home): the ODCS version and its scope.
- [OpenLineage dbt integration](https://openlineage.io/docs/integrations/dbt): capture modes, data tests as quality assertions, and the column-lineage condition.
- [OpenLineage provider for Airflow](https://airflow.apache.org/docs/apache-airflow-providers-openlineage/stable/guides/structure.html): the provider and client roles.
- [Design paper for the Commercial Data Management Platform](https://claude.ai/artifact/RWyeVyojAhEVfTdPW7VNj3): the parent design.

Not yet checked online: the OpenMetadata licence and the LEI format, which the spike confirms.
