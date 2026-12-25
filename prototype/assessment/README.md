# Source assessment

What each source system holds and where its data goes, so the data node can be designed on evidence. Brief: [briefs/ASSESS-01-source-assessment.md](briefs/ASSESS-01-source-assessment.md). Steps 1 to 6 are built: the source register and scan, reviewed mappings to the critical data elements, the gap report, declared lineage, owner approval of each flow, and lineage in the assistant.

**Trial only.** The four sources are the spike's synthetic files, standing in for four systems. Never point this at a real system or extract.

## Run

With the [approval portal](../workflow/README.md) running, from the repository root:

```sh
python3 prototype/spike/generate_sources.py --out /tmp/spike-run   # only if the folder is gone
set -a; source prototype/workflow/.env; set +a
prototype/workflow/.venv/bin/python prototype/assessment/scan_sources.py
```

Then open **Sources** in the portal.

## Draft the mappings

After a scan, with [Ollama](https://ollama.com) running and `llama3.1:8b` pulled, in the same shell:

```sh
prototype/workflow/.venv/bin/python prototype/assessment/draft_mappings.py
```

A model drafts which of the 25 elements in the division register each column holds, or none. **Sources** shows each draft and its state. A steward picks the element (or none) and sends it on; the element's owner approves. Running it again does not overwrite anything sent to an owner, and a rejected draft is not sent again.

**Expect to correct drafts.** On the 23 synthetic columns, `llama3.1:8b` asked once got 9 right and almost never answered "none"; asked again, yes or no, it got 18 right. It then missed some real mappings, so a draft of "none" shows the first suggestion too. These scores are against an answer key nobody has confirmed, on the same columns the method was chosen on, so expect worse on new sources.

## Read where each element is held

**Critical data elements** in the portal lists the 25 elements, and each element's page shows the systems that hold it (the page replaced the old Gap report). Ask the assistant the same, for example "Which source systems hold Tax ID?".

- Only an approved mapping counts. Drafts are listed beside it, labelled.
- An element with no approved source says how many columns are still unreviewed. It says "no source" only when every column of every system has been reviewed.
- Where several systems hold an element, the report does not say which is the source of record.
- Some elements are assigned or worked out, not held by a source, so "no source" is not always a gap.

## Lineage

**Lineage** in the portal shows which system feeds which, column by column, what each published field is made from, and the glossary term, definition and owner role on that field. It also lists published fields with no feed, and source columns that feed nothing.

The flows are the `feeds` list in [sources.yaml](sources.yaml). Each names two systems, how and how often, on what basis, and its columns: `into` is a field of the published contract, `use` is `copied`, `matched` or `calculated`. The page reads the file each time it loads, so an edit shows without a rescan.

- **Every flow is `declared`:** someone says so. The register refuses `observed` or `confirmed`, because nothing can show either yet.
- The four trial flows are what the spike's loader does, and a test fails if the two drift apart. That test is for the made-up trial only.
- A copied column mapped to a different element from the term on its field is marked **Check**.
- The assistant answers from the same view, for example "What feeds Exposure?", with each flow's approval.

### Add a flow in the portal

A steward who knows of a flow that is not in the register opens **Lineage** or **Review** and picks **Add a flow**. They choose the two systems or name new ones, say how and how often the data is sent and how they know, and list the columns. It goes straight to the sending system's owner, so two people are still involved.

- The flow is stored in the portal only. **[sources.yaml](sources.yaml) is not changed**, so the portal is its only record.
- A system named this way is not scanned, so its column names are not checked. It appears in the list for the next flow, but not on **Sources**.
- For a new sending system the steward picks the owner role, from the roles that have an approver.
- Only a flow into the system that `publishes: contract` (Client 360) must name published fields, and only it shows on the field tables. A flow between other systems lists its columns in the flows table.
- If the same two systems are later added to the register, `send_flows.py` sends the register's version as a change to review. Anything approved stays until then.
- A wrong flow is turned down by the owner. There is no delete.

### Get a flow approved

Send the register's flows to the portal, in the same shell as the scan:

```sh
prototype/workflow/.venv/bin/python prototype/assessment/send_flows.py
```

1. Sign in as `steward` and open a flow from **Review** (kind `flow`). Correct the columns, how it is sent or how often, then **Send to owner**, or reject the draft.
2. Sign in as the approver for the **sending** system's owner role, for example `approver-lending`, and approve, return or reject it.

- Lineage then shows that flow as **owner approved**. It is still not confirmed from the data.
- After a steward's correction, the portal holds the record and the register is only the first draft. Sending again does not undo the correction. A later change to that feed in the register arrives as a new draft, and the approved version stays until the change is approved.
- A rejected flow stays listed and feeds nothing.
- A feed removed from the register disappears, unless it was approved.

## The register

[sources.yaml](sources.yaml) is entered by hand: each system, its type, owner role, how data leaves it and which file to scan. Edit it and run the scan again. Owner roles are proposed.

## What the scan keeps

For each column: its name, type, blank count, number of different values, and rows that share a value with another row. **No value or row is kept**, printed or put in an error message. A file with no header row, or with rows of the wrong length, is refused, because its values could be taken for column names.

It reads CSV extracts with a header row. Reading a database is not built.

## Tests

```sh
prototype/workflow/.venv/bin/python -m unittest discover -s prototype/assessment/tests
```
