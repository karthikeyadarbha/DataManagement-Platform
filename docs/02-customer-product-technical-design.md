# Customer product: technical design for discussion

Dec 16, 2026 · @Kartheek Darbha

## In plain words: what the Customer product is

The Customer product gives each commercial client one ID and one trusted profile across our systems. A relationship manager opens one page and sees who the client is, what we lend, what they hold on deposit, and whether the numbers can be trusted.

Think of it as a passport for each client. Our lending, deposit and trade systems each know the client by a different local number. The Golden Customer ID is the one number that ties them together.

- **Who uses it:** relationship managers, credit analysts and business executives. Stewards keep names and rules right.
- **Why it is a product:** it has a named owner, a written promise of its contents (a data contract), a freshness label, a quality score and a certification status.
- **What it is not, for now:** a master-data hub for every entity in the bank, or a live feed. The trial covers one product, on synthetic data.

## Scope, sources and synthetic trial data

The first version covers commercial clients only, using three internal systems and one reference extract. All data is synthetic, so we know every true match and every planted error in advance.

| Source | What it holds | What matters for the customer key |
| --- | --- | --- |
| Lending system | Loans, limits, outstanding balances | Exposure figures; names as bankers typed them |
| Deposit system | Current and term accounts, balances | Deposit totals; names may differ from lending |
| Trade system | Trade and guarantee records | Counterparty names, often missing identifiers |
| Reference extract (synthetic) | Legal name, country, LEI, registration number | Strongest identifiers; stands in for a company registry feed |

Proposed trial size: 20,000 golden clients and about 45,000 source records, with duplicates included on purpose. Stage 1 confirms the numbers.

Each synthetic dataset ships with a manifest of the defects planted in it: duplicate clients, blank Tax IDs, late files, conflicting countries and name variants such as "Ltd" and "Limited".

Open question: whether the bank has a registry feed we can use instead of the synthetic extract. Out of scope for the trial: live onboarding feeds, retail clients and any real bank data.

## Architecture: four steps and one control plane

Each client record passes four pipeline steps, and a control plane checks each one. For the trial, everything runs as open-source containers on one GCP virtual machine. The registry in Git stays the source of truth; the catalog is a rebuildable index.

*Diagram: Four sources become one certified client profile, with a trail at every step (Customer data path: four steps and one control plane)*

Read left to right: sources land unchanged, four steps build the profile, and people see it only through the access layer.

| Component | Role in the trial | Notes |
| --- | --- | --- |
| PostgreSQL | Stores all four layers and serves the views | Open source; pin the major version |
| dbt Core | SQL models and data tests | Data tests are reported as quality assertions in lineage ([OpenLineage dbt guide](https://openlineage.io/docs/integrations/dbt)) |
| Apache Airflow | Schedules and runs loads | Its OpenLineage provider extracts job metadata and formats events; the client sends them ([Airflow guide](https://airflow.apache.org/docs/apache-airflow-providers-openlineage/stable/guides/structure.html)) |
| Splink | Fuzzy matching, a later stage | MIT licence per its [PyPI page](https://pypi.org/project/splink); runs in Python on DuckDB |
| OpenMetadata | Catalog and lineage view | Provisional; licence to confirm in the spike |
| Storefront API | Serves labels and the AI reader | Built and hosted by us on the same VM |

Trial VM sizing is a proposal: plan for 16 GB of memory and 4 vCPUs, to test in the spike.

## Data model: one golden record, one crosswalk, one published view

Four tables carry the customer product. Every row keeps its history, so a wrong merge can be reversed without losing the trail.

| Table | Purpose | Key fields | Rules |
| --- | --- | --- | --- |
| `golden_client` | One row per real-world client | golden\_client\_id, legal\_name, country\_code, lei, segment, status | Status is active, merged or closed; a merged client points to the surviving ID |
| `client_crosswalk` | Maps each source record to one golden ID | source\_system, source\_key, golden\_client\_id, valid\_from, valid\_to | One current row per source record; closed rows stay for audit |
| `match_decision` | Records each pair the rules considered | left\_key, right\_key, rule\_id, score, decision, decided\_by, decided\_at | Decision is auto\_match, steward\_match, steward\_reject or no\_match; nothing is deleted |
| `client_360` (published) | What bankers read | golden\_client\_id, legal\_name, country\_code, lei, lending\_exposure, deposit\_balance, as\_of, dq\_score, certification | Built only from certified inputs; totals reconcile to the sources |

The LEI is the global 20-character company code. Country codes use the two-letter ISO list. Tax IDs sit in a restricted column, covered in section 7.

Every row carries load\_id and loaded\_at, so any figure traces to the one load that produced it. Amounts keep their source currency. One agreed rate table converts them; the rate source is an open decision in section 11.

## Matching and survivorship: how records become one client

Four passes run in order. The first pass that fits decides, and every decision is written to `match_decision`.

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

When sources disagree, a priority list per attribute decides the published value. Proposal for legal name: reference extract first, then lending, deposits and trade. The list lives in Git, and any change needs steward approval. Ties go to the most recent load.

The pass 4 thresholds and the steward band are proposals. Stage 2 sets them against the synthetic ground truth, where the true identity of every record is known.

## Quality checks and certification: what must pass before anyone relies on it

Checks are rules kept in Git and run on every load. Each rule names its dimension, its threshold and its owner. Thresholds are proposals for Stage 1.

| Dimension | Rule for the customer product | Proposed threshold | On failure |
| --- | --- | --- | --- |
| Completeness | Tax ID present on each active client | Blank rate under 2% per source | Score falls; steward ticket above threshold |
| Validity | Tax ID matches its country format; country code is on the ISO list | 99.5% of rows pass | Score falls; steward ticket |
| Uniqueness | One active golden client per country and Tax ID | Zero duplicates | Load blocked |
| Consistency | Same client has the same country in every source | 98% agreement | Steward ticket |
| Reconciliation | client\_360 exposure equals the source total | Exact, to the cent | Load blocked |
| Timeliness | Each source file lands by the agreed time | By 06:00 local, T+1 (proposal) | Alert; storefront shows the data as stale |

Reconciliation is our check for accuracy: it proves the published numbers match their sources. The canvas test case runs on this table. A late file and a spike in blank Tax IDs lower the score and open one ticket to the named steward.

The storefront shows all six dimension scores side by side. One combined score waits until its formula and weights are agreed, as section 9 explains.

A product is certified only when all of these hold:

1. A valid contract, with a named owner and a definition for every field.
2. Every critical rule passes for an agreed number of consecutive loads (proposal: five).
3. Lineage events exist for every job that touches the product.
4. Every column carries a sensitivity tag.
5. An access policy is in place and matches Git.

AI-CERTIFIED adds a named AI use case and a named reviewer. Proposal: a failing critical rule removes certification on the next load, so the storefront and AI reader update without a manual step.

## Access, masking and AI gating: who sees what

Access follows the class of each column, not the table it sits in. Restricted values stay masked for everyone outside the steward and audit roles.

| Column class | Examples | Who reads it in the trial | Shown to other roles |
| --- | --- | --- | --- |
| Restricted | Tax ID | Stewards and the audit role | Last four characters only |
| Confidential | Legal name, exposure, balances | Relationship managers, credit analysts, executives | Not visible |
| Internal | Country, segment, status | All trial roles | Full value |

How the trial enforces this:

- Postgres roles and column privileges decide who reads which table and column.
- Masked views show the last four characters of a Tax ID to every role that is not a steward or auditor.
- Row-level security for relationship managers is one test case, scoped to two managers. The bank's book-of-business mapping is not in the synthetic data, so the test uses a made-up mapping.
- Policies live in Git. A script renders them to grants and policies on each deploy, and a drift check compares the live database with Git every day.

AI gating works at query time. The AI reader connects with its own database role, which sees only published views of AI-CERTIFIED products. A product that loses certification drops out of AI reads at once.

Every read through the storefront API and AI reader writes an access log row: who, which product, which certification version and when. Database-level audit is a later step. The trial relies on the API access log.

## Lineage, contracts and catalog: how the trail is kept

Each product has one contract file in Git, and every job reports its own lineage. The catalog only displays what Git and the jobs provide.

The contract is an ODCS YAML file, pinned to version 3.2.0 of the standard. It lists fields, types, owner, freshness promise and quality rules. The conformance gate validates it before any release ([Bitol documentation](https://bitol-io.github.io/open-data-contract-standard/latest/home)).

The trail for one figure runs back from the screen to the source:

1. The storefront shows the figure with its load date and certification version.
2. client\_360 is the dbt model that produced the figure, and its lineage event names the inputs.
3. The matching tables, golden\_client and client\_crosswalk, feed that model.
4. The standardised tables feed the matching step, and Airflow records each run.
5. A loader job fills the landing table and emits an event that names the legacy extract as its input.
6. The legacy extract is the mainframe file itself, listed in the source register.

Four parts make this work in the trial:

- **dbt runs.** The `dbt-ol run` wrapper sends events to the OpenLineage endpoint. Data tests are reported as quality assertions ([OpenLineage dbt guide](https://openlineage.io/docs/integrations/dbt)).
- **Airflow jobs.** Events come from the Airflow provider, as section 3 notes.
- **Legacy feeds.** The loader emits the event itself, naming the legacy system as input. This is the semi-automated approach the canvas lacks, and it addresses the biggest audit risk.
- **Column lineage.** The OpenLineage dbt guide says column lineage appears only when a parsing setting is on, but does not say how to switch it on. We test it on ten key fields. Where automatic parsing fails, a mapping file in Git fills the gap, and the storefront marks which fields used it.

OpenMetadata, the provisional catalog, receives tables, owners and glossary terms from Git through its API, then receives the lineage events. Tables and owners must exist before events reference them, so the sync job runs first. The catalog can be rebuilt from Git, so losing it loses no rules. Raw lineage events also go to a Postgres table, so lineage can be replayed.

## Verdicts on technical choices: needed, premature or not needed

Each choice gets one verdict, a reason and a rough cost. Costs rank effort against each other only; the trial replaces them with real figures.

| Technical choice | Verdict | Why | Relative cost |
| --- | --- | --- | --- |
| PostgreSQL for storage and serving | Needed | Portable and familiar; enough for trial volumes | Low |
| dbt Core for standardising and tests | Needed | SQL and tests in one place; test results reach lineage | Low to medium |
| Airflow for scheduling and lineage events | Needed | Scheduling and retries; job-level lineage comes with it | Medium; heavy locally |
| Deterministic matching in four passes | Needed now | Measurable and explainable to stewards | Medium |
| Splink probabilistic matching | Premature | Add only if pass 4 misses true duplicates above the agreed share | Medium |
| Full master-data hub product | Not needed | The golden ID is scoped to clients; the crosswalk is enough | High |
| Golden ID with history | Needed | Makes merges reversible and audit-ready | Low |
| Reconciliation check | Needed | Cheapest check with the highest audit value | Low |
| Combined trust score | Premature | Needs an agreed formula and weights; show dimensions instead | Low to medium |
| Policy engine service | Not needed for trial | Grants generated from Git are enough; revisit at Stage 3 | Medium |
| Row-level security for relationship managers | Needed as one test | Tests the access model without the full book mapping | Medium |
| AI-CERTIFIED check at query time | Needed | Keeps uncertified data away from AI use; small to build | Low |
| Full AI command centre | Premature | Speed, cost and failure behaviour are untested | High |
| Column lineage by automatic parsing | Test in trial | Docs do not say how to enable it; a mapping file is the fallback | Medium |
| Loader-emitted lineage for legacy feeds | Needed | Closes the biggest gap in the canvas | Low to medium |
| Streaming ingestion and real-time matching | Premature | Batch T+1 suits the trial; the freshness need is an open decision | High |

The trust score, the full AI command centre and real-time work stay premature. Each has a smaller version in this design.

## Trial test plan: how we will know it works

The generator knows the true identity of every record, so matching accuracy is measured exactly, not estimated. A fixed seed gives the same data on every run, so results compare week to week. Each planted defect appears at a known rate, so a missed defect is a measured miss.

Three test layers run:

- **Unit tests** check each matching pass and each quality rule on small hand-made examples.
- **dbt tests** run on every model in every load.
- **One end-to-end run** on the full synthetic set runs at each stage gate, not after every change.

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

Stage 1 agrees these targets. Stage 2 measures the trial against them. The Stage 3 swap test reruns the same tests with one cloud adapter.

## Decisions to freeze before build

Eleven decisions shape the build. Proposed answers are in the sections above.

1. Pass 4 thresholds and the steward band (section 5).
2. Survivorship order per attribute (proposal: reference extract, then lending, deposits, trade).
3. Source of exchange rates, and the date convention for exposures.
4. Freshness promise per source (proposal: lands by 06:00 local, T+1).
5. Sensitivity classes for Tax ID, LEI and exposure, inside the single scheme still open in the design paper.
6. Row-level security for relationship managers: in the trial as a test, or deferred.
7. Catalog: OpenMetadata or DataHub, after the spike.
8. Orchestrator and trial VM size (Airflow; 16 GB and 4 vCPUs proposed).
9. Trial volumes (proposal: 20,000 golden clients and about 45,000 source records).
10. Reconciliation tolerance (proposal: exact, to the cent).
11. Certification: consecutive passing loads (proposal: five), and who signs the gate.

Items 1 to 5 freeze before the synthetic generator is built. The rest freeze before the trial starts.

### Sources

- [Open Data Contract Standard, Bitol documentation](https://bitol-io.github.io/open-data-contract-standard/latest/home): the ODCS version and its scope.
- [OpenLineage dbt integration](https://openlineage.io/docs/integrations/dbt): capture modes, data tests as quality assertions, and the column-lineage condition.
- [OpenLineage provider for Airflow](https://airflow.apache.org/docs/apache-airflow-providers-openlineage/stable/guides/structure.html): the provider and client roles.
- [Splink on PyPI](https://pypi.org/project/splink): MIT licence, DuckDB quickstart, larger-volume backends.
- [Design paper for the Commercial Data Management Platform](https://claude.ai/artifact/RWyeVyojAhEVfTdPW7VNj3): the parent design.

Not yet checked online: the OpenMetadata licence, Splink's speed at our volumes, and the LEI format, which the spike confirms.
