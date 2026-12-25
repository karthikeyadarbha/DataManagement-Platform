-- Spike schema (throwaway). The loader drops and recreates these tables on every run.
-- Every column of the Customer data contract (contract/customer.odcs.yaml) is here.
-- Two columns are the spike's own and stay: client_crosswalk.record_id (the spike's
-- sources carry a record ID, not a separate client number) and match_reason.
DROP TABLE IF EXISTS match_decision;
DROP TABLE IF EXISTS client_360;
DROP TABLE IF EXISTS client_crosswalk;
DROP TABLE IF EXISTS golden_client;

CREATE TABLE golden_client (
  golden_id TEXT PRIMARY KEY,
  status TEXT NOT NULL CHECK (status IN ('active', 'merged', 'closed')),
  surviving_golden_id TEXT REFERENCES golden_client (golden_id),  -- only for a merged client
  legal_name TEXT NOT NULL,
  country TEXT NOT NULL,
  tax_id TEXT NOT NULL UNIQUE,
  lei TEXT,                    -- where the client holds one
  registration_number TEXT,
  load_id TEXT NOT NULL,
  load_time TIMESTAMPTZ NOT NULL
);

CREATE TABLE client_crosswalk (
  source TEXT NOT NULL,        -- reference, lending, deposits or trade
  record_id TEXT NOT NULL,     -- reference_id, lending_id, account_id or trade_id
  local_client_id TEXT NOT NULL,  -- the client's own number in that system (the record ID here)
  valid_from TIMESTAMPTZ NOT NULL,
  valid_to TIMESTAMPTZ,        -- NULL for the current row
  golden_id TEXT REFERENCES golden_client (golden_id),  -- NULL when unmatched
  match_reason TEXT NOT NULL,  -- exact_tax_id, blank_tax_id, no_tax_id_in_source, no_reference_match
  load_id TEXT NOT NULL,
  load_time TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (source, record_id, valid_from)
);

CREATE TABLE match_decision (
  decision_id TEXT PRIMARY KEY,
  left_source TEXT NOT NULL,
  left_local_client_id TEXT NOT NULL,
  right_source TEXT NOT NULL,
  right_local_client_id TEXT NOT NULL,
  decision TEXT NOT NULL CHECK (decision IN ('auto_match', 'steward_match', 'steward_reject', 'no_match')),
  rule_used TEXT NOT NULL,
  score NUMERIC,
  decided_by TEXT NOT NULL,    -- the rule engine or a named steward
  decided_at TIMESTAMPTZ NOT NULL,
  load_id TEXT NOT NULL,
  load_time TIMESTAMPTZ NOT NULL
);

CREATE TABLE client_360 (
  load_id TEXT NOT NULL,
  golden_id TEXT NOT NULL REFERENCES golden_client (golden_id),
  currency TEXT NOT NULL,
  exposure_total BIGINT NOT NULL,       -- sum of lending exposure_amount, personal loans included
  personal_exposure_total BIGINT NOT NULL,  -- the part of exposure_total from personal loans
  personal_loan_count INTEGER NOT NULL, -- number of personal lending rows
  exposure_as_of_date DATE,             -- NULL where there is no lending
  deposit_total BIGINT NOT NULL,        -- sum of deposits balance_amount
  deposit_as_of_date DATE,              -- NULL where there are no deposits
  load_time TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (golden_id, currency)
);
