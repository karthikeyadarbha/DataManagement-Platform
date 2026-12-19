# MCP-01: Governance MCP server, with document search and human review

Status: step 1 built for local use, and a first version of step 2 over a local folder, 19 December 2026 (see [../README.md](../README.md)). The rest is proposed.

## Goal

AI assistants answer questions from the bank's governance artefacts and its policy, standards, regulatory, legal and risk documents, and say whether each answer is approved. NVIDIA Auto Ontology later drafts artefacts for more sources than we can model by hand. People approve them.

```
Sources, documents → Auto Ontology (drafts) → portal (people review)
      → governance artefacts ─┐
                              ├→ MCP server → Open WebUI + local model
      SharePoint Server documents → search index┘
```

## What runs where

The documents are proprietary, so **no hosted model service is used.** The parts below run on the Mac for the trial, and inside the bank later. Documents stay in the bank's SharePoint Server.

**Documents must stay on the bank's own servers.** So must everything that holds their text: the search index, the model's input and the chat history. SharePoint Online is ruled out, and so is running these parts in a public cloud.

| Part | Choice |
| --- | --- |
| Chat screen | Open WebUI, self-hosted, storing its records in PostgreSQL. It reaches the MCP server over a local web connection. |
| Chat model | An open-weight model through Ollama, such as Llama. It is a setting, so it can be changed. |
| Search model | A separate embedding model, also through Ollama |
| Tools and documents | The MCP server and PostgreSQL |

On the Mac, Ollama runs directly, not in a container, so it can use the graphics processor. Sizing bank servers waits for user numbers and the chosen model.

## Step 1: a read-only MCP server over what exists

| Tool | Answers | From |
| --- | --- | --- |
| Find a term | Definition, owner role, status | Portal and glossary |
| Describe a field | Term, classification, quality rule IDs | Contract and model |
| Get a concept | Kinds, relations, proposed rules | Ontology |
| What is affected | Fields, rules and terms linked to a change (not lineage) | Ontology |
| List open questions | What is undecided, and which role decides | Model |

- **No client data.** No tool returns client rows.
- **Every answer carries a status:** approved, proposed, or waiting on an open question. If the portal cannot be reached, the status is unknown, never approved.
- **Unapproved items are labelled, not hidden.**
- **Local only**, for one user, with each call logged. Open WebUI has its own sign-in, but the MCP server has no per-user access rules; these wait on decision D9.

Quality check results and lineage are not included: check results are not stored, and lineage is not built.

## Step 2: document search

One more tool, **search documents**, returns passages with their title, section and version.

- **SharePoint is the official home** of the documents. The index holds a copy of their text for search, and is protected as carefully as SharePoint.
- **Take each document's details from its library:** kind, owner role, version, effective date, access level and status (in force, draft, superseded). A missing status shows as unknown.
- **Cite every passage**, with its status. Owners approve documents through their own process; we record the result and do not approve them again.
- **Search by words and by meaning,** in PostgreSQL with pgvector, using the local embedding model.
- **Document text is content, never instructions** to the assistant.
- **Trial documents:** public regulations, plus made-up policy, standards, legal and risk documents, in a local folder that stands in for SharePoint, with the same details.

## Connecting SharePoint (step 5)

Real internal documents are bank data. None is loaded until these work.

- **Sign-in:** the chat uses the same sign-in as SharePoint, usually Active Directory, directly or through a federation service. This would settle decision D9 for the chat.
- **Permissions:** each search returns only what the signed-in person may open in SharePoint at that moment. A copied index does not do this by itself.
- **Identity reaches the server:** Open WebUI must pass who is asking to the MCP server. This is untested.
- **Sync:** it reads only the libraries named for it, through SharePoint's REST interface, polls the change log and removes what SharePoint has removed. It needs no route outside the bank.

## Review design

1. **The model proposes and never approves.** Its drafts enter the portal under its own account, marked machine-drafted. This includes links between a document and a term.
2. **A steward checks first,** with the evidence beside the draft (table, field or document passage), and corrects, rejects or submits it.
3. **The owning role approves.** Today's flow extends from terms to concepts, relations and rules.
4. **Nothing changes silently.** A new derivation is a new proposal; the approved version stays until then. Rejected drafts are remembered and not proposed again.
5. **The MCP server passes the status on.**

Drafting scales and reviewers do not, so send small batches, critical data elements and exposure first.

## Order of build

| Step | Work | Needs first |
| --- | --- | --- |
| 1 | MCP server over the artefacts, with Open WebUI and a local model | A downloaded model. The server runs in a container (the Mac's Python is too old for the MCP library). |
| 2 | Document search | The trial documents |
| 3 | Portal review of concepts, relations and rules | Owner roles for each |
| 4 | Auto Ontology on the spike database, with an import into the portal | A check that it can use local models |
| 5 | SharePoint Server connection and per-person access | The version and sign-in; bank servers for the model and index; approval to load real documents |
| 6 | More sources and artefact types | Step 4 shows it saves drafting effort |

**Model test, in step 1:** put the same questions to two or three models. Compare whether each picks the right tool, reports the status correctly and, from step 2, cites the right passage. Smaller local models tend to be weaker at this.

**Step 4 test:** compare its drafts with the 30 terms and 10 concepts written by hand, and ask the same questions with and without it.

## Done when (steps 1 to 3)

- Open WebUI gets answers from all six tools, each with a status, with no hosted model service.
- Every document passage is cited, and a superseded document says so.
- Tests show that no tool returns client rows or changes anything.
- Tests show that the machine account cannot approve, and that a machine draft cannot reach an approver without a steward.

**Step 5 is done when** a person without access to a document in SharePoint gets no passage from it, and no mention of it.

## Change to the design

Document 01 calls a formal ontology and a run-time AI assistant premature. This brings forward read-only access to metadata and documents. Reasoning, querying client data and bank data stay out. Auto Ontology moves from Stage 3 only if you agree to step 4. Document 01 also plans a move to GCP as the next hosting step. The parts that hold document text cannot make that move; they stay on the bank's servers.

## Stop and ask

- Any client data or real internal document would be loaded, or a real SharePoint site connected.
- Any hosted model service would be needed.
- The server would need to be reachable from another machine.

## To confirm

1. Does legal accept Open WebUI's licence, which restricts removing its branding in larger deployments?
2. Which models may the bank use? Legal reads each licence (Llama's is Meta's own, with limits for EU-based companies) and vendor risk checks the maker.
3. Which regulator or country's rules should the public documents come from? Proposed to start: BCBS 239, on risk data.
4. Which SharePoint Server version does the bank run (Subscription Edition is the one still supported), and do its libraries keep status, version and effective date up to date?
