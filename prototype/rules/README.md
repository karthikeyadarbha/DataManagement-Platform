# Drafted rules

**Draft.** The rules are drafted by a model from the supplied documents. A person must approve each one in the portal.

| File | What it is |
| --- | --- |
| `standards.rules.yaml` | Rules from STD-001, SOP-002 and ART-003 |
| `bcbs239.rules.yaml` | Rules from BCBS 239 |
| `*.rules.md` | The same rules rendered for reading (written by the tools) |
| `source.baseline.yaml` | Hashes of the source text the rules were last checked against |
| `quality-strategy.md` | How quality is stated at attribute level |

## When a document changes

```sh
workflow/.venv/bin/python rules/changes.py            # which sections changed, and which rules cite them
# re-draft those rules in the YAML, then:
workflow/.venv/bin/python rules/changes.py --accept   # record that the rules match the new text
workflow/.venv/bin/python refresh.py                  # everything else
```

`changes.py` compares each section's text, as words, with the baseline. A change in spacing or page breaks does not count. It lists sections no rule cites too, because a new requirement may be in one. It never edits a rule.

## `refresh.py`

Run from `prototype/` after any rule edit. It stops at the first problem:

1. **changes**: stops if a source document changed and the rules were not yet re-checked.
2. **owners**: adds a proposed owner (Data Management Lead) for any rule without one, and says so.
3. **rules**: confirms every quote is still in the section it cites and rewrites the `.rules.md` files.
4. **ontology**: rebuilds the graphs, diagrams, quality matrix and trace pages.
5. **tests**: rules, model and ontology (`--full` adds the portal and the assistant).
6. **portal**: backs up the database, then loads new or reworded rules as **drafts**. Skipped with `--no-portal`, or if Docker or the portal is not running.

It never approves a rule and never accepts a change. An approved rule whose wording changes goes back to review. The assistant and the portal's Quality page read the files themselves, so neither needs a restart for a rule change. A new concept or relation is still an edit to `ontology/governance.concepts.yaml`, and a new check is still code in `checks/`.
