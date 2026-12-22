# Draft rules from the standard and the procedure

**Proposed. No person has reviewed these rules.** A model drafted them; a script confirmed that each quote is in the section cited, not that the rule reads it correctly.

Sources: CPB-DG-STD-001: Data Governance Charter & Standards Addendum, version 1.1 (draft); CPB-DG-SOP-002: BAU Data Stewardship Playbook & DQ Incident SOP, version 1.1 (draft); CPB-DG-ART-003: CDE Register, BIAN Glossary & ODCS Contract Pack, version 1.1 (draft).

Both documents are drafts, and the changes they propose are not approved. A rule built on a changed line says so.

44 rules. Today: met 1, partly 18, not yet 25.

| Rule | What it requires | Check | Today |
| --- | --- | --- | --- |
| STD-01 | Every data product and critical data element carries one of the five classification tags (PUBLIC, INTERNAL, CONFIDENTIAL-COMM, RESTRICTED-PRIVATE-VIP, MNPI-WALLED) before it is certified. | automatic | partly |
| STD-02 | A field tagged RESTRICTED-PRIVATE-VIP is masked by default, its access needs the Business Owner's approval, and every query on it is logged where it cannot be changed. | partly | not yet |
| STD-03 | Data tagged MNPI-WALLED is blocked to Private Wealth Advisory roles unless Compliance has approved a wall crossing. | automatic | not yet |
| STD-04 | A Commercial role can see that a UBO exists for a borrower, never that person's Private Banking balances, notes or holdings. | partly | not yet |
| STD-05 | Every data product has an ODCS v3.x contract file in Git that passes its schema check. | automatic | met |
| STD-06 | Every data product names one approved BIAN Service Domain. | automatic | not yet |
| STD-07 | Every pipeline run of a data product emits an OpenLineage event, so column-level lineage stays current. | automatic | not yet |
| STD-08 | Every physical table and API of a product binds to a concept of the thin-slice ontology. | automatic | partly |
| STD-09 | A dataset reaches an AI model or an agent only while it holds an active AI-CERTIFIED status. | automatic | not yet |
| STD-10 | AI-CERTIFIED needs a rolling 30-day Trust Score of at least 95% and no open blocker incident. | automatic | not yet |
| STD-11 | Before certification each product has an active Business Data Owner and a complete lineage trace to authoritative sources. | partly | partly |
| STD-12 | Every business metric and join path uses only approved glossary definitions. | automatic | not yet |
| STD-13 | The Business Data Owner approves a glossary term or KPI formula; the Data Management Lead and Stewards prepare it. A steward cannot approve their own submission. | automatic | partly |
| STD-14 | A dispute between divisions or a regulatory breach that is still open after 48 hours is escalated to the Chief Data Office. | automatic | not yet |
| SOP-01 | A product's contract names a Business Data Owner, a Business Data Steward and a Technical Custodian before it goes to review. | automatic | partly |
| SOP-02 | Every column holding sensitive or personal data has a classification tag. | partly | partly |
| SOP-03 | A passed conformance check opens a review for the assigned steward, who completes it within 3 business days. | automatic | partly |
| SOP-04 | A product becomes CERTIFIED only after both steward and owner sign off; a failed check leaves it DRAFT with the reasons listed. | automatic | partly |
| SOP-05 | A change to a term used in regulatory reporting needs Compliance to approve as well as the owner. | partly | not yet |
| SOP-06 | Approving a changed term raises its version and notifies the owners of every downstream product. | automatic | partly |
| SOP-07 | Each product's Trust Score is the weighted sum of its six dimension scores, with those weights. | automatic | not yet |
| SOP-08 | A Trust Score below 85% opens a P1 incident; 85% to below 95% opens a P2. | automatic | not yet |
| SOP-09 | Every incident is given one of four root causes: Legacy Source Defect, Pipeline Bug, Schema Drift or Reference Code Mismatch. | automatic | not yet |
| SOP-10 | An incident is closed by the system only after two clean runs in a row bring the score back above its threshold. | automatic | not yet |
| SOP-11 | An exception request must state the standard breached, the reason, the compensating controls and the date it will be fixed. | automatic | not yet |
| SOP-12 | An exception ends within 90 days if High Risk, within 180 days if Medium or Low. | automatic | not yet |
| SOP-13 | Business Data Owner approves a Medium or Low exception, the Executive Sponsor a High one at the Council, and both need Risk or Compliance sign-off. | automatic | not yet |
| SOP-14 | Every approved exception is in the exception register, shown on the product's label, and reminded 14 days before it expires. | automatic | not yet |
| SOP-15 | For a KPI and an as-of date the platform returns one bundle: the approved definition and owner on that date, the lineage, the quality history and exceptions then, and the access log. | partly | partly |
| STD-15 | Every published field traces column by column to a source column of a sending system, not only table to table. | automatic | partly |
| STD-16 | Every lineage trace ends at a system marked authoritative for that data. | automatic | not yet |
| SOP-16 | A product cannot go to steward review until its lineage hook and its quality telemetry hook are both configured. | automatic | not yet |
| SOP-17 | For any glossary term, the graph lists every downstream data product, dashboard, regulatory report and AI model linked to it. | partly | partly |
| SOP-18 | An exception request shows its blast radius: the fields, flows and downstream consumers the waived rule protects. | partly | not yet |
| SOP-19 | The lineage map for a metric can be shown as it stood on a past date, with the flows and column mappings then in force. | partly | not yet |
| SOP-20 | A quality incident on a field points, through lineage, to the upstream system where the fault lies and its custodian. | partly | not yet |
| ART-01 | A required attribute that carries a register CDE has a not-null completeness check at severity BLOCKER. | automatic | partly |
| ART-02 | A product has at least one completeness or validity check at severity BLOCKER before it can be certified. | automatic | not yet |
| ART-03 | Every attribute that carries a CDE ID has a classification tag that is one of the five. | automatic | partly |
| ART-04 | A legal entity identifier is 20 characters and follows ISO 17442. | automatic | not yet |
| ART-05 | A Golden Party ID identifies one client and is not shared with another. | automatic | partly |
| ART-06 | A tax ID follows a government-issued format (EIN, PAN or TIN). | partly | partly |
| SOP-21 | The null rate of every register CDE attribute is watched; a rise of more than 2% opens a P1 incident. | automatic | partly |
| SOP-22 | Each table is loaded by the next day; a missed load opens a P2 incident. The load time attribute carries the check. | automatic | partly |

## STD-01. Every data product and critical data element carries one of the five classification tags (PUBLIC, INTERNAL, CONFIDENTIAL-COMM, RESTRICTED-PRIVATE-VIP, MNPI-WALLED) before it is certified.

> must carry an explicit classification tag before certification (STD-001 section 4)

- **Applies to:** every published field and every data product
- **Check:** automatic
- **Passes:** client_360.exposure_total carries CONFIDENTIAL-COMM.
- **Fails:** A published field with no tag, or with a tag outside the five.
- **Today (partly):** All 39 published fields carry a tag (25 INTERNAL, 14 CONFIDENTIAL-COMM). The data product itself has none, and no certification step exists.
- **To settle:** Is the tag on the product the highest tag of its fields?
- **Steward:** agree / change / reject:

## STD-02. A field tagged RESTRICTED-PRIVATE-VIP is masked by default, its access needs the Business Owner's approval, and every query on it is logged where it cannot be changed.

> Mandatory identifier masking, ... explicit Business Owner ... approval, and 100% immutable query audit logging. (STD-001 section 4)

- **Applies to:** fields tagged RESTRICTED-PRIVATE-VIP
- **Check:** partly
- **Passes:** A VIP field is returned masked; an approved access request exists; the query log shows the read.
- **Fails:** A VIP field returned in clear, or read with no approval on record, or with no log line.
- **Today (not yet):** No field is tagged RESTRICTED-PRIVATE-VIP, there is no access request step and the query log is not immutable.
- **To settle:** Which fields are VIP? The register classifies the UBO identity as VIP (change C3, unconfirmed).
- **Steward:** agree / change / reject:

## STD-03. Data tagged MNPI-WALLED is blocked to Private Wealth Advisory roles unless Compliance has approved a wall crossing.

> Strict Ethical Wall ... enforcement; automated block preventing Private Wealth Advisory access without Compliance wall- ... crossing approval. (STD-001 section 4)

- **Applies to:** fields tagged MNPI-WALLED
- **Check:** automatic
- **Passes:** A Wealth Advisory user is refused a wall-tagged field; with a recorded Compliance approval the read is allowed.
- **Fails:** A Wealth Advisory user reads a wall-tagged field with no approval on record.
- **Today (not yet):** No field is tagged MNPI-WALLED and the prototype has no user roles for Wealth Advisory.
- **To settle:** Who keeps the list of walled items? The standard names examples only.
- **Steward:** agree / change / reject:

## STD-04. A Commercial role can see that a UBO exists for a borrower, never that person's Private Banking balances, notes or holdings.

> Private Banking portfolio balances, advisory notes, and wealth holdings must remain strictly masked and inaccessible to Commercial roles. (STD-001 section 5)

- **Applies to:** any field joining a commercial borrower to a private client
- **Check:** partly
- **Passes:** A commercial relationship manager sees "UBO exists" and no Private Banking amount.
- **Fails:** Any Private Banking balance, note or holding returned to a Commercial role.
- **Today (not yet):** The prototype holds commercial clients only (decision D17). No Private Banking data and no role separation.
- **To settle:** Does a personal loan to the UBO count as Private Banking data (open question 4)?
- **Steward:** agree / change / reject:

## STD-05. Every data product has an ODCS v3.x contract file in Git that passes its schema check.

> All products must publish an Open Data Contract Standard (ODCS v3.x) YAML manifest stored in Git. (STD-001 section 6)

- **Applies to:** every data product
- **Check:** automatic
- **Passes:** contract/customer.odcs.yaml declares apiVersion v3.2.0 and passes the schema check.
- **Fails:** A product with no contract file, or a contract with another standard or version.
- **Today (met):** The Customer product has an ODCS v3.2.0 contract in Git. Approvals are kept in the portal, not in Git.
- **To settle:** Does "stored in Git" still hold for approved contracts, given approvals are decided outside Git?
- **Steward:** agree / change / reject:

## STD-06. Every data product names one approved BIAN Service Domain.

> Every Data Product must map to an approved BIAN Service Domain (STD-001 section 6)

- **Applies to:** every data product
- **Check:** automatic
- **Passes:** The contract names Party Reference Data Management from the approved list.
- **Fails:** No domain named, or a name not on the approved list.
- **Today (not yet):** The contract names the domain client-identity, which is not a BIAN name. No approved list is in the prototype.
- **To settle:** Who keeps the approved BIAN list, and which domain is the Customer product?
- **Steward:** agree / change / reject:

## STD-07. Every pipeline run of a data product emits an OpenLineage event, so column-level lineage stays current.

> Product pipelines must emit OpenLineage events on every deployment/run (STD-001 section 6)

- **Applies to:** every pipeline of a data product
- **Check:** automatic
- **Passes:** Each run in the schedule has a matching event.
- **Fails:** A run with no event.
- **Today (not yet):** No pipeline emits events. The prototype holds lineage that stewards declared; the flows await owner review.
- **To settle:** Can the legacy sources emit events at all, or is declared lineage the fallback?
- **Steward:** agree / change / reject:

## STD-08. Every physical table and API of a product binds to a concept of the thin-slice ontology.

> All physical tables and operational APIs must bind to the Division's Thin-Slice Governance Ontology (10 core entities) (STD-001 section 6)

- **Applies to:** every physical table and API
- **Check:** automatic
- **Passes:** Each of the four product tables names the concept it holds.
- **Fails:** A table with no concept, or a concept not in the ontology.
- **Today (partly):** The model has 9 entities and no API is described. The standard says 10 core entities and lists none (change C5).
- **To settle:** Which are the 10 entities? Until the standard lists them the check has nothing to compare to.
- **Steward:** agree / change / reject:

## STD-09. A dataset reaches an AI model or an agent only while it holds an active AI-CERTIFIED status.

> No Commercial or Private Banking dataset may be used for AI model training, fine-tuning, or RAG/agentic retrieval unless it holds an active AI-CERTIFIED badge (STD-001 section 7)

- **Applies to:** every dataset an agent or model reads
- **Check:** automatic
- **Passes:** The agent's read of a dataset with an active badge is allowed.
- **Fails:** A read by a model or agent of a dataset with no badge, or an expired one.
- **Today (not yet):** No AI-CERTIFIED status exists in the prototype.
- **To settle:** Do governance documents and check results the assistant reads count as datasets?
- **Steward:** agree / change / reject:

## STD-10. AI-CERTIFIED needs a rolling 30-day Trust Score of at least 95% and no open blocker incident.

> Rolling 30-day Product Trust Score ≥ 95% with zero open BLOCKER DQ incidents. (STD-001 section 7)

- **Applies to:** every product with an AI-CERTIFIED badge
- **Check:** automatic
- **Passes:** Score 96% over 30 days and no open P1: badge stays.
- **Fails:** Score 94.9%, or any open P1: badge is suspended.
- **Today (not yet):** No Trust Score is computed. See SOP-08.
- **To settle:** "BLOCKER" is not a severity in the SOP (P1 is called Blocker). Is P1 meant?
- **Steward:** agree / change / reject:

## STD-11. Before certification each product has an active Business Data Owner and a complete lineage trace to authoritative sources.

> Active Business Data Owner and complete OpenLineage trace to authoritative sources. (STD-001 section 7)

- **Applies to:** every product and every field
- **Check:** partly
- **Passes:** Every field of client_360 traces to a named source system with an owner.
- **Fails:** A field with no owner, or a trace that ends before a source.
- **Today (partly):** Owner is a proposed role, no person named. Declared lineage flows await owner review.
- **To settle:** Who decides a source is authoritative?
- **Steward:** agree / change / reject:

## STD-12. Every business metric and join path uses only approved glossary definitions.

> All business metrics and join paths bound to approved Business Glossary definitions. (STD-001 section 7)

- **Applies to:** every metric and join path of a product
- **Check:** automatic
- **Passes:** Each term in exposure_total's formula is approved.
- **Fails:** A metric that uses a term that is proposed or missing.
- **Today (not yet):** All 46 glossary terms are proposed; none approved.
- **To settle:** Is a join path a documented relationship in the model, or a query?
- **Steward:** agree / change / reject:

## STD-13. The Business Data Owner approves a glossary term or KPI formula; the Data Management Lead and Stewards prepare it. A steward cannot approve their own submission.

> Define & Approve Business Glossary / ... I A R C C (STD-001 section 2)

- **Applies to:** every glossary term and KPI formula
- **Check:** automatic
- **Passes:** A term submitted by a steward is approved by the owner role named for it.
- **Fails:** Approval by the submitter, or by someone who is not the owner.
- **Today (partly):** The portal has stewards submit and owners approve, and keeps the history. Nothing is approved yet. Owner roles are proposed and unconfirmed.
- **To settle:** Who is the Business Data Owner for each term? The portal asks for confirmation.
- **Steward:** agree / change / reject:

## STD-14. A dispute between divisions or a regulatory breach that is still open after 48 hours is escalated to the Chief Data Office.

> Unresolved cross-division disputes or regulatory breaches escalate within 48 hours to the Enterprise Chief Data Office (STD-001 section 3)

- **Applies to:** every open dispute and regulatory breach
- **Check:** automatic
- **Passes:** An item open for 49 hours has an escalation recorded.
- **Fails:** An item open for 49 hours with no escalation.
- **Today (not yet):** The portal has no dispute or breach item and no timers.
- **To settle:** When does the 48 hours start, and who records the escalation?
- **Steward:** agree / change / reject:

## SOP-01. A product's contract names a Business Data Owner, a Business Data Steward and a Technical Custodian before it goes to review.

> named Business Data Owner, Business Data Steward and Technical Custodian (SOP-002 section 1)

- **Applies to:** every product contract
- **Check:** automatic
- **Passes:** The contract's team lists all three roles.
- **Fails:** A contract missing any of the three.
- **Today (partly):** The contract's team lists one owner role, unassigned. No steward or custodian is listed.
- **To settle:** Change C1 (the three roles) is unconfirmed.
- **Steward:** agree / change / reject:

## SOP-02. Every column holding sensitive or personal data has a classification tag.

> classification tags assigned to all sensitive/PII columns (SOP-002 section 1)

- **Applies to:** every column of a product
- **Check:** partly
- **Passes:** tax_id, legal_name carry a tag above INTERNAL where the tag table says so.
- **Fails:** A personal-data column tagged PUBLIC or with no tag.
- **Today (partly):** All 39 fields have a tag. Nothing identifies which columns are personal data.
- **To settle:** Who lists the sensitive columns, so the check has something to test?
- **Steward:** agree / change / reject:

## SOP-03. A passed conformance check opens a review for the assigned steward, who completes it within 3 business days.

> a ticket routes to the assigned Business Data Steward to verify plain-English descriptions and KPI formula alignment within 3 business days. (SOP-002 section 1)

- **Applies to:** every product in IN_REVIEW
- **Check:** automatic
- **Passes:** Review opened Monday, finished Wednesday.
- **Fails:** A review still open on the fourth business day.
- **Today (partly):** The portal records when a steward checks an item. It does not count business days or raise a late warning.
- **To settle:** Is a late review escalated, and to whom?
- **Steward:** agree / change / reject:

## SOP-04. A product becomes CERTIFIED only after both steward and owner sign off; a failed check leaves it DRAFT with the reasons listed.

> Upon Steward and Business Owner sign-off, the product is published to the Business Storefront (SOP-002 section 1)

- **Applies to:** every product
- **Check:** automatic
- **Passes:** CERTIFIED shows two sign-offs on record.
- **Fails:** CERTIFIED with fewer than two, or DRAFT with no reasons after a failed check.
- **Today (partly):** Each item needs a steward check and an owner decision. The product itself has no lifecycle state, and no storefront exists.
- **To settle:** Is CERTIFIED granted per product or per version?
- **Steward:** agree / change / reject:

## SOP-05. A change to a term used in regulatory reporting needs Compliance to approve as well as the owner.

> If the term impacts regulatory reporting (e.g., BCBS 239 exposure), Compliance is automatically added as a co-approver. (SOP-002 section 2)

- **Applies to:** terms used in regulatory reporting
- **Check:** partly
- **Passes:** A change to Exposure shows an owner and a Compliance approval.
- **Fails:** The same change approved by the owner alone.
- **Today (not yet):** The portal has steward and owner roles only; no Compliance co-approval.
- **To settle:** Who marks a term as regulatory, and who is the Compliance approver?
- **Steward:** agree / change / reject:

## SOP-06. Approving a changed term raises its version and notifies the owners of every downstream product.

> increments the term version, and notifies downstream Product Owners. (SOP-002 section 2)

- **Applies to:** every approved term change
- **Check:** automatic
- **Passes:** Version 2 to 3, with notices to each downstream owner.
- **Fails:** A change with the same version, or with no notice.
- **Today (partly):** The glossary file has one version for the whole file, and a history entry for each decision. There is no per-term version and no notice. The assistant can list the flows that carry a term (get_lineage); there is no notice step.
- **To settle:** Version each term, or the glossary as a whole?
- **Steward:** agree / change / reject:

## SOP-07. Each product's Trust Score is the weighted sum of its six dimension scores, with those weights.

> Trust Score = 0.25(Completeness) + 0.25(Accuracy) + 0.20(Timeliness) + 0.15(Consistency) + 0.10(Validity) + 0.05(Uniqueness) (SOP-002 section 3)

- **Applies to:** every product
- **Check:** automatic
- **Passes:** Scores 100, 100, 100, 100, 100, 90 give 99.5.
- **Fails:** A score computed with other weights, or with a dimension missing.
- **Today (not yet):** Checks give pass or fail per rule. The contract tags six rules with a dimension but uses 'conformity', which is not one of the six.
- **To settle:** How is a dimension score made from pass/fail results? The SOP does not say.
- **Steward:** agree / change / reject:

## SOP-08. A Trust Score below 85% opens a P1 incident; 85% to below 95% opens a P2.

> Trust Score < 85%, CDE null (SOP-002 section 3)
>
> Trust Score 85% to below 95% (SOP-002 section 3)

- **Applies to:** every product
- **Check:** automatic
- **Passes:** Score 84% opens P1; 90% opens P2.
- **Fails:** Score 84% with no incident, or logged as P2.
- **Today (not yet):** No Trust Score and no incident ticket.
- **To settle:** What is a "CDE null spike > 2%": over what period and against what baseline?
- **Steward:** agree / change / reject:

## SOP-09. Every incident is given one of four root causes: Legacy Source Defect, Pipeline Bug, Schema Drift or Reference Code Mismatch.

> Steward and Custodian classify the issue (SOP-002 section 3)

- **Applies to:** every DQ incident
- **Check:** automatic
- **Passes:** Incident carries "Schema Drift".
- **Fails:** An incident with no cause, or a cause outside the four.
- **Today (not yet):** The prototype has no incident record.
- **To settle:** Can an incident have more than one cause?
- **Steward:** agree / change / reject:

## SOP-10. An incident is closed by the system only after two clean runs in a row bring the score back above its threshold.

> closes the ticket only after two consecutive clean telemetry runs restore the Trust Score above threshold. (SOP-002 section 3)

- **Applies to:** every DQ incident
- **Check:** automatic
- **Passes:** Two clean runs, score restored, ticket closed.
- **Fails:** Closed after one clean run, or closed by hand.
- **Today (not yet):** No incidents and no telemetry runs.
- **To settle:** Can a steward close an incident by hand with a reason?
- **Steward:** agree / change / reject:

## SOP-11. An exception request must state the standard breached, the reason, the compensating controls and the date it will be fixed.

> specifying the breached standard, business justification, compensating controls, and target remediation date. (SOP-002 section 4)

- **Applies to:** every exception request
- **Check:** automatic
- **Passes:** A request with all four filled in.
- **Fails:** A request missing any of the four.
- **Today (not yet):** The prototype has no exception request.
- **To settle:** Is the standard breached a rule ID, or free text?
- **Steward:** agree / change / reject:

## SOP-12. An exception ends within 90 days if High Risk, within 180 days if Medium or Low.

> Exceptions are never permanent (maximum 90 days for High Risk; 180 days for Medium/Low Risk). (SOP-002 section 4)

- **Applies to:** every approved exception
- **Check:** automatic
- **Passes:** High Risk exception with 60 days to run.
- **Fails:** High Risk exception with an expiry 120 days out.
- **Today (not yet):** No exception register.
- **To settle:** Can an exception be renewed? "Never permanent" does not say.
- **Steward:** agree / change / reject:

## SOP-13. Business Data Owner approves a Medium or Low exception, the Executive Sponsor a High one at the Council, and both need Risk or Compliance sign-off.

> The Business Data Owner approves Medium/Low Risk exceptions. The Division Executive Sponsor approves High Risk exceptions at the Monthly Council. Both require Risk/Compliance sign-off. (SOP-002 section 4)

- **Applies to:** every approved exception
- **Check:** automatic
- **Passes:** High Risk exception with Sponsor approval and Compliance sign-off.
- **Fails:** High Risk exception approved by the owner alone.
- **Today (not yet):** No exception workflow.
- **To settle:** Change C3 (the Sponsor approves High Risk) is unconfirmed, and STD-001 change C2 may say otherwise for regulatory exceptions.
- **Steward:** agree / change / reject:

## SOP-14. Every approved exception is in the exception register, shown on the product's label, and reminded 14 days before it expires.

> Approved waivers are logged in the Governance Exception Register (SOP-002 section 4)
>
> Automated reminders trigger 14 days prior to expiry. (SOP-002 section 4)

- **Applies to:** every approved exception
- **Check:** automatic
- **Passes:** Exception expiring on 1 March has a reminder on 15 February.
- **Fails:** An approved exception missing from the register, or no reminder.
- **Today (not yet):** No exception register and no reminders.
- **To settle:** Who receives the reminder?
- **Steward:** agree / change / reject:

## SOP-15. For a KPI and an as-of date the platform returns one bundle: the approved definition and owner on that date, the lineage, the quality history and exceptions then, and the access log.

> Approved Business Definition, Formula, and Accountable Owner on that date. (SOP-002 section 5)
>
> Immutable Access Audit Log showing who (or which AI service account) queried the underlying product. (SOP-002 section 5)

- **Applies to:** every request from an auditor or regulator
- **Check:** partly
- **Passes:** Asking for Exposure as of a past date returns all four parts.
- **Fails:** A bundle missing a part, or showing today's definition for a past date.
- **Today (partly):** The portal keeps a dated history of each decision, and lineage is declared. No Trust Score history, no exception log, no access audit log, and no bundle export.
- **To settle:** Which period must the history cover?
- **Steward:** agree / change / reject:

## STD-15. Every published field traces column by column to a source column of a sending system, not only table to table.

> the Governance Plane maintains end-to-end column-level traceability. (STD-001 section 6)

- **Applies to:** every published field
- **Check:** automatic
- **Passes:** client_360.exposure_total traces to lending.exposure_amount, calculated by summing for each client and currency.
- **Fails:** A published field fed by a source table, with no source column named.
- **Today (partly):** Column mappings are declared for 11 of the 39 published fields. The other 28 have none.
- **To settle:** Does a field built from several columns need every column listed?
- **Steward:** agree / change / reject:

## STD-16. Every lineage trace ends at a system marked authoritative for that data.

> complete OpenLineage trace to authoritative sources. (STD-001 section 7)

- **Applies to:** every end of a lineage trace
- **Check:** automatic
- **Passes:** A trace for golden_client.tax_id ends at the Client reference extract, marked authoritative.
- **Fails:** A trace that ends at a system nobody has marked authoritative, or stops before any source.
- **Today (not yet):** The source register has no authoritative mark on a system.
- **To settle:** Who designates a source authoritative, and can two systems both be authoritative for one field?
- **Steward:** agree / change / reject:

## SOP-16. A product cannot go to steward review until its lineage hook and its quality telemetry hook are both configured.

> OpenLineage and DQ telemetry hooks configured. (SOP-002 section 1)

- **Applies to:** every product submitted for onboarding
- **Check:** automatic
- **Passes:** A contract that lists both hooks passes the gate.
- **Fails:** A contract with the lineage hook missing is held at DRAFT with the reason listed.
- **Today (not yet):** No hook is configured, and the portal has no onboarding gate.
- **To settle:** What is a hook in this platform: a setting in the contract, or a call the pipeline makes?
- **Steward:** agree / change / reject:

## SOP-17. For any glossary term, the graph lists every downstream data product, dashboard, regulatory report and AI model linked to it.

> identify all downstream Data Products, Executive Dashboards, Regulatory Reports, and AI Models linked to that term. (SOP-002 section 2)

- **Applies to:** every glossary term change
- **Check:** partly
- **Passes:** A change to Exposure lists client_360.exposure_total and each report that reads it.
- **Fails:** A report that reads the field and is missing from the list.
- **Today (partly):** The ontology lists the fields, quality rules and terms linked to a term. The register holds no dashboards, reports or AI models, so nothing downstream of the product is listed.
- **To settle:** Where are dashboards, reports and AI models recorded, and who keeps them current?
- **Steward:** agree / change / reject:

## SOP-18. An exception request shows its blast radius: the fields, flows and downstream consumers the waived rule protects.

> evaluates blast radius using the Knowledge Graph. (SOP-002 section 4)

- **Applies to:** every exception request
- **Check:** partly
- **Passes:** A request to waive B239-05 lists exposure_total, its flows and its downstream reports.
- **Fails:** A request approved with no blast radius on record.
- **Today (not yet):** No exception request exists, and no downstream consumers are held.
- **To settle:** Is blast radius a list, or a count and a severity?
- **Steward:** agree / change / reject:

## SOP-19. The lineage map for a metric can be shown as it stood on a past date, with the flows and column mappings then in force.

> evidence for a specific Commercial or Private Bank metric as of a historical date, (SOP-002 section 5)
>
> End-to-End Column Lineage Map (SOP-002 section 5)

- **Applies to:** every audit request for a metric and an as-of date
- **Check:** partly
- **Passes:** Asking for Exposure as of a date last quarter shows the flows that were in the register then.
- **Fails:** A map that shows today's flows for a past date.
- **Today (not yet):** Flows in the source register carry no start or end date. The portal logs approvals with dates, but the register is a file.
- **To settle:** How far back must the map reach, and is a change to the source register itself approved and dated?
- **Steward:** agree / change / reject:

## SOP-20. A quality incident on a field points, through lineage, to the upstream system where the fault lies and its custodian.

> Custodian fixes the upstream issue; (SOP-002 section 3)

- **Applies to:** every quality incident
- **Check:** partly
- **Passes:** An incident on exposure_total names the lending system and its owner role.
- **Fails:** An incident with no upstream system when lineage exists for the field.
- **Today (not yet):** No incident record exists, and the source register names an owner role per system but no custodian.
- **To settle:** Is the Technical Custodian the system owner, or a different role?
- **Steward:** agree / change / reject:

## ART-01. A required attribute that carries a register CDE has a not-null completeness check at severity BLOCKER.

> golden-party-id-not-null ... metric: nullValues mustBe: 0 dimension: completeness severity: BLOCKER (ART-003 section 2)

- **Applies to:** every required attribute that carries a register CDE ID
- **Check:** automatic
- **Passes:** golden_client.golden_id has a check that nullValues must be 0, at severity BLOCKER.
- **Fails:** A required CDE attribute with no not-null check, or with a check that has no severity.
- **Today (partly):** checks.py runs a not-null check (BLOCKER) on every required register-CDE attribute of the published tables, in the database. It runs only once this rule is approved. It does not stop a load, and the contract file does not yet list the check.
- **To settle:** The template shows the check on one attribute and marks it proposed. The register does not say it applies to every CDE attribute.
- **Steward:** agree / change / reject:

## ART-02. A product has at least one completeness or validity check at severity BLOCKER before it can be certified.

> At least one completeness or validity rule with severity BLOCKER is registered under (ART-003 section 3)

- **Applies to:** every product submitted for certification
- **Check:** automatic
- **Passes:** The contract lists one completeness check marked BLOCKER.
- **Fails:** A contract whose checks name no severity.
- **Today (not yet):** The contract has six checks and none carries a severity.
- **To settle:** Is a validity check enough on its own, or must a completeness check exist for every table?
- **Steward:** agree / change / reject:

## ART-03. Every attribute that carries a CDE ID has a classification tag that is one of the five.

> Every column mapped to a CDE ( customProperties cdeId ) carries a valid classification (ART-003 section 3)

- **Applies to:** every attribute that carries a CDE ID
- **Check:** automatic
- **Passes:** client_360.exposure_total carries CDE-014 and the tag CONFIDENTIAL-COMM.
- **Fails:** A CDE attribute with no tag, or a tag outside the five.
- **Today (partly):** Every published attribute carries one of the five tags. No gate runs the check.
- **To settle:** The register and the contract may disagree on a tag. Which wins (see STD-001 change C3)?
- **Steward:** agree / change / reject:

## ART-04. A legal entity identifier is 20 characters and follows ISO 17442.

> Global 20-character ISO 17442 code (ART-003 section 1)

- **Applies to:** attributes that carry CDE-002
- **Check:** automatic
- **Passes:** A lei value of 20 letters and digits that passes the ISO 17442 format.
- **Fails:** A lei of 19 characters, or with a character the standard does not allow.
- **Today (not yet):** No check tests golden_client.lei. The conformity check CUS-VAL-01 is on the table, not the attribute.
- **To settle:** The register gives length and the standard's name only. Are the check digits tested too?
- **Steward:** agree / change / reject:

## ART-05. A Golden Party ID identifies one client and is not shared with another.

> Unique bank-wide identifier linking a (ART-003 section 1)

- **Applies to:** attributes that carry CDE-001
- **Check:** automatic
- **Passes:** Each golden_id value appears for one client only.
- **Fails:** One golden_id on two clients.
- **Today (partly):** The uniqueness check CUS-UNQ-01 is on the golden_client table. It is not tied to the attribute.
- **To settle:** Is a surviving ID after a merge still unique to one client?
- **Steward:** agree / change / reject:

## ART-06. A tax ID follows a government-issued format (EIN, PAN or TIN).

> Government-issued tax ID ... (EIN/PAN/TIN) (ART-003 section 1)

- **Applies to:** attributes that carry CDE-004
- **Check:** partly
- **Passes:** A United States value in the EIN format.
- **Fails:** A value in none of the formats, such as a company registration number.
- **Today (partly):** CUS-VAL-01 tests format on the golden_client table. Which formats it accepts is not written in the contract.
- **To settle:** Which countries' formats are accepted? Change C1 already removed CIN.
- **Steward:** agree / change / reject:

## SOP-21. The null rate of every register CDE attribute is watched; a rise of more than 2% opens a P1 incident.

> CDE null ... spike > 2%, or regulatory/MNPI (SOP-002 section 3)

- **Applies to:** attributes that carry a register CDE ID
- **Check:** automatic
- **Passes:** Null rate of tax_id goes from 3% to 4%: no incident.
- **Fails:** Null rate goes from 3% to 6% with no P1 opened.
- **Today (partly):** checks.py measures the null rate of every register-CDE attribute in the database, compares it with the last recorded load and opens one P1 incident per attribute that rose by more than 2 percentage points. It runs only once this rule is approved. The first load only records a baseline.
- **To settle:** 2% of what: a rise in percentage points, or a relative rise? Over which period? The check reads it as percentage points since the last load, because the rule's own examples (3% to 4% passes, 3% to 6% fails) only hold that way. The regulatory or MNPI trigger is not tested.
- **Steward:** agree / change / reject:

## SOP-22. Each table is loaded by the next day; a missed load opens a P2 incident. The load time attribute carries the check.

> or T+1 freshness SLA ... missed (SOP-002 section 3)

- **Applies to:** the load time attribute of every published table
- **Check:** automatic
- **Passes:** golden_client.load_time is within one day of the source date.
- **Fails:** A table whose newest load_time is two days old, with no P2 opened.
- **Today (partly):** The contract has a timeliness check CUS-TIM-01 on client_360 only. The other three tables have none.
- **To settle:** Does T+1 mean the next calendar day or the next business day?
- **Steward:** agree / change / reject:

## Sections with no rule

Check this list: a requirement may be hiding in it.

| Section | Why |
| --- | --- |
| STD-001 1 | Purpose and scope: no data rule. |
| STD-001 2 | The other RACI rows (charter, product registration, certification, DQ triage, VIP access, AI status, exceptions) are covered by SOP-04, SOP-13 and STD-02; the charter approval row is a board decision. |
| STD-001 3 | Weekly stand-up and monthly council: meetings, not data rules. Only the 48-hour escalation is drafted (STD-14). |
| SOP-002 1 | Steps 1 and 2 are the gate that STD-05 to STD-08 and SOP-01 and SOP-02 already cover. |
| SOP-002 3 | P3 incidents and the detail of the Triage and Resolve times: the matrix's other values need the SLA clocks first. |
| SOP-002 2 | Steps 1 and 2 (propose a term, trace downstream impact) are working steps; the prototype's portal and assistant already do them. |
