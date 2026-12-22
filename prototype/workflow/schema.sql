CREATE TABLE IF NOT EXISTS users (
  username TEXT PRIMARY KEY,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('viewer', 'steward', 'approver')),
  owner_role TEXT,
  CHECK ((role = 'approver') = (owner_role IS NOT NULL))
);

CREATE TABLE IF NOT EXISTS questions (
  id INTEGER PRIMARY KEY,
  question TEXT NOT NULL,
  owner TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS terms (
  id TEXT PRIMARY KEY,
  position INTEGER NOT NULL,
  name TEXT NOT NULL,
  definition TEXT NOT NULL,
  owner TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('proposed', 'approved')),
  cde TEXT,
  fields JSONB NOT NULL DEFAULT '[]',
  related JSONB NOT NULL DEFAULT '[]',
  open_question INTEGER REFERENCES questions (id),
  history JSONB NOT NULL DEFAULT '[]',
  version INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS proposals (
  id SERIAL PRIMARY KEY,
  term_id TEXT NOT NULL REFERENCES terms (id),
  base_version INTEGER NOT NULL,
  old_definition TEXT NOT NULL,
  new_definition TEXT NOT NULL,
  reason TEXT NOT NULL,
  proposed_by TEXT NOT NULL REFERENCES users (username),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  state TEXT NOT NULL DEFAULT 'open'
    CHECK (state IN ('open', 'approved', 'rejected', 'returned')),
  decided_by TEXT REFERENCES users (username),
  decided_at TIMESTAMPTZ,
  decision_reason TEXT
);

-- One open proposal per term.
CREATE UNIQUE INDEX IF NOT EXISTS one_open_proposal
  ON proposals (term_id) WHERE state = 'open';

CREATE TABLE IF NOT EXISTS comments (
  id SERIAL PRIMARY KEY,
  term_id TEXT NOT NULL REFERENCES terms (id),
  author TEXT NOT NULL REFERENCES users (username),
  body TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS log (
  id SERIAL PRIMARY KEY,
  at TIMESTAMPTZ NOT NULL DEFAULT now(),
  username TEXT NOT NULL,
  action TEXT NOT NULL,
  term_id TEXT,
  detail TEXT NOT NULL DEFAULT ''
);

-- Concepts, relations and rules under review. A model drafts them, a steward
-- checks them and the owning role approves them.
ALTER TABLE users DROP CONSTRAINT IF EXISTS users_role_check;
ALTER TABLE users ADD CONSTRAINT users_role_check
  CHECK (role IN ('viewer', 'steward', 'approver', 'drafter'));

-- The account that model drafts arrive under. No one can sign in as it.
INSERT INTO users (username, password_hash, role)
  VALUES ('model-drafter', '!', 'drafter') ON CONFLICT (username) DO NOTHING;

CREATE TABLE IF NOT EXISTS items (
  id TEXT PRIMARY KEY,
  position INTEGER NOT NULL,
  kind TEXT NOT NULL
    CHECK (kind IN ('concept', 'relation', 'model rule', 'quality rule')),
  title TEXT NOT NULL,
  statement TEXT NOT NULL,        -- the wording under review
  drafted TEXT NOT NULL,          -- the wording the model last sent
  approved TEXT,                  -- the wording in force, if any
  evidence JSONB NOT NULL,
  owner TEXT NOT NULL,
  drafted_owner TEXT NOT NULL,
  owner_basis TEXT NOT NULL,
  first_batch BOOLEAN NOT NULL,
  state TEXT NOT NULL
    CHECK (state IN ('drafted', 'submitted', 'approved', 'rejected')),
  checked_by TEXT REFERENCES users (username),
  open_question INTEGER REFERENCES questions (id),
  rejected JSONB NOT NULL DEFAULT '[]',  -- refused wordings, not drafted again
  history JSONB NOT NULL DEFAULT '[]',
  version INTEGER NOT NULL DEFAULT 1
);

ALTER TABLE log ADD COLUMN IF NOT EXISTS item_id TEXT;

-- Results of the checks that run_checks.py makes. Added to, never changed.
CREATE TABLE IF NOT EXISTS check_results (
  id SERIAL PRIMARY KEY,
  run_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  rule_id TEXT NOT NULL,
  outcome TEXT NOT NULL CHECK (outcome IN ('pass', 'fail', 'not run')),
  counts BOOLEAN NOT NULL,   -- the rule was approved, in the wording checked
  detail TEXT NOT NULL,
  tests TEXT NOT NULL,
  not_tested TEXT NOT NULL
);

-- What scan_sources.py found in each registered source: names and counts only,
-- never a value. One row per source for each run.
CREATE TABLE IF NOT EXISTS source_scans (
  id SERIAL PRIMARY KEY,
  run_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  source_id TEXT NOT NULL,
  name TEXT NOT NULL,
  type TEXT NOT NULL,
  owner TEXT NOT NULL,
  leaves_by TEXT NOT NULL,
  frequency TEXT NOT NULL,
  row_count INTEGER,
  columns JSONB NOT NULL DEFAULT '[]',
  problem TEXT               -- why it was not scanned
);

-- Mappings of source columns to critical data elements are reviewed as items.
ALTER TABLE items DROP CONSTRAINT IF EXISTS items_kind_check;
ALTER TABLE items ADD CONSTRAINT items_kind_check
  CHECK (kind IN ('concept', 'relation', 'model rule', 'quality rule', 'mapping',
                  'flow'));
ALTER TABLE items ADD COLUMN IF NOT EXISTS element TEXT;           -- CDE ID or 'none'
ALTER TABLE items ADD COLUMN IF NOT EXISTS approved_element TEXT;

-- Flows between systems are reviewed as items too. The columns they carry:
ALTER TABLE items ADD COLUMN IF NOT EXISTS flow JSONB;
ALTER TABLE items ADD COLUMN IF NOT EXISTS approved_flow JSONB;

-- Null counts of register-CDE attributes, one row per attribute for each run of the
-- checks. Added to, never changed. The last row of an attribute is what the next run
-- compares with.
CREATE TABLE IF NOT EXISTS quality_measures (
  id SERIAL PRIMARY KEY,
  measured_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  attribute TEXT NOT NULL,
  rows_total BIGINT NOT NULL CHECK (rows_total >= 0),
  nulls BIGINT NOT NULL CHECK (nulls >= 0 AND nulls <= rows_total)
);
CREATE INDEX IF NOT EXISTS quality_measures_attribute ON quality_measures (attribute, id DESC);

-- Data quality incidents opened by a check that counts. At most one is open for a rule
-- and attribute, which the database enforces. Closing one is a person's act (manage.py).
CREATE TABLE IF NOT EXISTS dq_incidents (
  id SERIAL PRIMARY KEY,
  opened_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  rule_id TEXT NOT NULL,
  attribute TEXT NOT NULL,
  severity TEXT NOT NULL CHECK (severity IN ('P1', 'P2', 'P3')),
  detail TEXT NOT NULL,
  state TEXT NOT NULL DEFAULT 'open' CHECK (state IN ('open', 'closed')),
  closed_at TIMESTAMPTZ,
  closed_by TEXT,
  closing_note TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS one_open_incident
  ON dq_incidents (rule_id, attribute) WHERE state = 'open';
