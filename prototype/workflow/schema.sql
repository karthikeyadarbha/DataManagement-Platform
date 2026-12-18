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
