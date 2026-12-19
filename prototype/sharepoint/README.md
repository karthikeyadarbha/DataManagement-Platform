# Documents (stands in for SharePoint)

Put documents here as you would in SharePoint. The assistant can then search them.

**Public or made-up documents only.** This computer is not a bank server, and real internal documents must not be copied here. Do not ask a hosted AI tool to open a real one either.

## Add a document

1. Copy the file (PDF, `.md` or `.txt`) into one of the libraries: `policy`, `standards`, `procedures`, `regulatory`, `legal` or `risk`.
2. Add one line to `register.csv`. Open it in a spreadsheet and save it as CSV.

| Column | What to write |
| --- | --- |
| `file` | Library and file name, for example `policy/kyc.pdf` |
| `title` | The document's title |
| `owner_role` | Who is responsible for it |
| `version` | As printed on it |
| `effective_date` | `YYYY-MM-DD` |
| `status` | `in force`, `draft` or `superseded`. Left empty, it shows as unknown. |
| `access` | `open` or `restricted` |
| `source_url` | Where it was downloaded from, if anywhere |

**A file is served only when it has a line with `access` = `open`.** Restricted documents are never returned, because there is no sign-in to check who may see them.

Nothing in `originals` (uploads as received) or `corrections` (sources of corrected versions) is searched. Both stay out of Git.

Changes take effect at the next search. A scanned PDF with no text in it cannot be searched.
