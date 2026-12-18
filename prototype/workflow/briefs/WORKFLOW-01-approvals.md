# WORKFLOW-01: Review and approval web portal

Status: built for local use, 18 December 2026. Covers the minimal half of decision D5 (component C12, work package WP7).

## Goal

Business users review and approve glossary terms in a web portal. Reviews, decisions and history all live in the portal. **No user needs Git**, and nothing waits on a Git step.

## Roles

| Role | Can | Cannot |
| --- | --- | --- |
| Viewer | Read everything except the log | Comment, propose or decide |
| Steward | Read, comment, propose a change, see the log | Decide |
| Approver | Read, comment, approve, reject or return terms owned by their owner role, see the log | Decide on their own proposal, or on another owner's term |

Users are created from the command line, not on a screen. Test users are made up, because no approvers are named.

## Review and approval steps

1. A steward edits a term's definition and submits it with a reason. An approver may instead approve a term as it stands.
2. Stewards and approvers comment on the proposal in the portal.
3. The approver sees the old and new text, then approves, rejects or returns it. Rejecting or returning needs a reason.
4. Approval takes effect at once: the term shows as `approved`, with who, when and why in its history.
5. The portal refuses to approve a term that waits on an open question, or that changed after the proposal was made.
6. The term's approver can record the answer to that question, which unblocks that term.
7. An approved definition stays in force while a change is pending. It changes only when the change is approved.

## Screens

Sign in · Glossary (filter by status and owner) · Term (definition, fields, relations, comments, history, actions) · My queue · Model and contract (read only) · Log

## How it is built

- Python web app (Flask) and PostgreSQL, each in a container, in `prototype/workflow/`. The same containers run on a Mac or a hosted server.
- **The portal's database is the record** for terms, comments, decisions and history. It is loaded once from `customer.glossary.yaml`.
- The log is append-only: the app's database user can add rows but not change or delete them.
- Because the database is the only record, it is **backed up daily**, and a restore is tested.
- A command exports the approved glossary to YAML for developers and the model check. It is one-way, and no approval depends on it.
- Passwords are salted and hashed (PBKDF2). Forms carry a CSRF token. All text is escaped.

## Hosting

Build and test on the Mac first (`127.0.0.1` only). Then put the same containers on one small server with HTTPS, which fits the design's single cloud-neutral VM. Before it is reachable from the internet: sign-in through an identity provider instead of local passwords (decision D9), access limited to named users, and backups running. The provider, cost and account are not yet chosen.

## Done when

- Tests show that each "Cannot" above is refused by the server, not just hidden on screen.
- Tests show that a stale or blocked term cannot be approved, and every decision appears in the log.
- A backup restores to the same terms, comments and history.
- After an export, `model_tool.py` still passes.

## Not in this version

Quality rule approvals (next, same flow), bank sign-on, routed approvals, reminders, escalation, council, tamper-proof audit, retention, lineage, quality scores, Client 360 pages.

**Limits to state to anyone who sees it:** the sign-in is a stand-in, approvals are not evidence for audit, and no bank data may be loaded. The full workflow is a gate before any bank data (Gate E).

## Stop and ask

- A term needs two approvers, or an approver needs a delegate.
- The catalog (OpenMetadata) is chosen to hold term approvals.
- Anything needs a real person's details beyond a user name.

## To confirm

1. Are the three roles and the rule "no deciding on your own proposal" right?
2. Is terms only enough for version 1, with quality rules next?
3. Where should it be hosted, and is there a bank identity provider to sign in with? Local for now.
