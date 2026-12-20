# ASSESS-01: Source assessment for the data node

Status: steps 1 to 6 built for local use, 20 December 2026.

## Goal

The data owner sets the data strategy. The business data architect has to design the data node to meet it. Before designing, the architect needs to know, for each critical data element: **which systems hold it, how good it is there, and what is missing.** The platform cannot answer that today.

## What it does

| Part | Gives the architect | Comes from |
| --- | --- | --- |
| **Source register** | Each system: name, type (legacy, data lake, data asset, application), owner role, how data leaves it, how often | Entered by hand |
| **Source scan** | Its tables and columns, with types, row counts, blanks and repeated values | A program reading an extract or database, read only |
| **Mapping** | Which column holds which critical data element | Drafted by a local model, then reviewed |
| **Gap report** | Each element with no approved source, one, or several, with the scan's counts | Worked out from the above |

- **No client data leaves the source.** The platform keeps names and counts, never values or rows.
- **The model proposes and never approves.** A steward checks each mapping and the element's owner approves it, in the portal.
- **Unapproved mappings are shown and labelled.** The gap report counts only approved ones.
- **The report does not choose the source of record.** Where several systems hold an element, its owner decides.
- **The assistant can answer from it,** for example "Which systems hold Tax ID?"

## Trial

The four synthetic files already in the spike stand in for four systems: reference, lending, deposits and trade. The 25 elements in the division register are the list to map against.

The answers are known in advance, so the trial can be marked:

| Element | The report should show |
| --- | --- |
| Legal name | All four, under four different column names |
| Tax ID | Three; trade has none |
| LEI | Reference only |
| Industry classification | No source |

This also answers open question 1, "Which identifiers does each source hold?", for the synthetic sources.

## Order of build

| Step | Work |
| --- | --- |
| 1 | Source register and scan of the four files |
| 2 | Mapping drafts, with review in the portal |
| 3 | Gap report in the portal and the assistant |
| 4 | Declared lineage: feeds in the register, shown in the portal with business terms |
| 5 | A steward checks each flow and the sending system's owner approves it, in the portal |
| 6 | The assistant answers lineage questions, labelling each flow's approval |

Auto Ontology follows: it could draft concepts and mappings from the scan, if it can run on a local model.

## Done when

- The gap report shows the four results above.
- Tests show that no stored or returned item holds a source value.
- Tests show that a model's mapping cannot be approved without a steward's check.

## Not in this version

Connections to real systems or a data lake, observed or confirmed lineage, moving or transforming data, designing the data node, and scoring which source is best.

## Stop and ask

- Any real system, extract or client data would be used.
- Any hosted model service would be needed.

## To confirm

1. **Should this wait for the catalogue?** The design already plans a catalogue (OpenMetadata, provisional). Catalogue tools usually scan and profile sources, so the scan here may duplicate it. The register entries, mappings and gap report would still be needed. Proposed: keep the scan small and able to be replaced.
2. Who owns the source register, and who owns each system?
3. Is "critical data elements first" the right scope, or does the architect need every column assessed?
4. Which real systems would come first, and in what form can each supply an extract?
