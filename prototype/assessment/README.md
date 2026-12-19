# Source assessment

What each source system holds, so the data node can be designed on evidence. Brief: [briefs/ASSESS-01-source-assessment.md](briefs/ASSESS-01-source-assessment.md). Steps 1 to 3 are built: the source register and scan, reviewed mappings to the critical data elements, and the gap report.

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

## Read the gap report

**Gap report** in the portal lists the 25 elements with the systems that hold each. Ask the assistant the same, for example "Which source systems hold Tax ID?".

- Only an approved mapping counts. Drafts are listed beside it, labelled.
- An element with no approved source says how many columns are still unreviewed. It says "no source" only when every column of every system has been reviewed.
- Where several systems hold an element, the report does not say which is the source of record.
- Some elements are assigned or worked out, not held by a source, so "no source" is not always a gap.

## The register

[sources.yaml](sources.yaml) is entered by hand: each system, its type, owner role, how data leaves it and which file to scan. Edit it and run the scan again. Owner roles are proposed.

## What the scan keeps

For each column: its name, type, blank count, number of different values, and rows that share a value with another row. **No value or row is kept**, printed or put in an error message. A file with no header row, or with rows of the wrong length, is refused, because its values could be taken for column names.

It reads CSV extracts with a header row. Reading a database is not built.

## Tests

```sh
prototype/workflow/.venv/bin/python -m unittest discover -s prototype/assessment/tests
```
