-- Spike schema (throwaway). The loader drops and recreates these tables on every run.
DROP TABLE IF EXISTS client_360;
DROP TABLE IF EXISTS client_crosswalk;
DROP TABLE IF EXISTS golden_client;

CREATE TABLE golden_client (
  golden_id TEXT PRIMARY KEY,
  tax_id TEXT NOT NULL UNIQUE,
  legal_name TEXT,
  country TEXT
);

CREATE TABLE client_crosswalk (
  source TEXT NOT NULL,        -- reference, lending, deposits or trade
  record_id TEXT NOT NULL,     -- reference_id, lending_id, account_id or trade_id
  golden_id TEXT REFERENCES golden_client (golden_id),  -- NULL when unmatched
  match_reason TEXT NOT NULL,  -- exact_tax_id, blank_tax_id, no_tax_id_in_source, no_reference_match
  PRIMARY KEY (source, record_id)
);

CREATE TABLE client_360 (
  golden_id TEXT NOT NULL REFERENCES golden_client (golden_id),
  currency TEXT NOT NULL,
  exposure_total BIGINT NOT NULL,       -- sum of lending exposure_amount, personal loans included
  deposit_total BIGINT NOT NULL,        -- sum of deposits balance_amount
  personal_loan_count INTEGER NOT NULL, -- number of personal lending rows
  PRIMARY KEY (golden_id, currency)
);
