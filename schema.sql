-- Article 11 fixture (hypothetical system built by TECHU for this article).
-- PostgreSQL 16. Everything lives in schema a11; running this file DROPS it first (CASCADE).
-- Run it only on a database made for this test.
-- Simplified fixture, not production bitemporal DDL: no constraint prevents overlapping periods.

DROP SCHEMA IF EXISTS a11 CASCADE;
CREATE SCHEMA a11;
SET search_path = a11;

-- Unit price master with two time axes:
--   valid time       [valid_from, valid_to)       : when the price applies to business
--   transaction time [recorded_at, superseded_at) : when the system held this row as true
-- tax_rate (%) is a rule stored as data.
CREATE TABLE unit_price (
  item          text        NOT NULL,
  price         integer     NOT NULL,
  tax_rate      integer     NOT NULL,
  valid_from    date        NOT NULL,
  valid_to      date        NOT NULL DEFAULT 'infinity',
  recorded_at   timestamptz NOT NULL,
  superseded_at timestamptz NOT NULL DEFAULT 'infinity'
);

-- What was actually issued. Insert only (see trigger below).
-- lines = the inputs the calculator used; calc_version = which calculator.
CREATE TABLE invoice_issued (
  invoice_no   text        PRIMARY KEY,
  billing_date date        NOT NULL,
  issued_at    timestamptz NOT NULL,
  calc_version text        NOT NULL,
  lines        jsonb       NOT NULL,
  tax_total    integer     NOT NULL,
  total        integer     NOT NULL
);

CREATE FUNCTION reject_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'invoice_issued is insert-only';
END $$;

CREATE TRIGGER invoice_issued_insert_only
  BEFORE UPDATE OR DELETE ON invoice_issued
  FOR EACH ROW EXECUTE FUNCTION reject_change();

-- Recalculations are stored next to the issued record, never over it.
CREATE TABLE recalculation (
  id            bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  invoice_no    text        NOT NULL REFERENCES invoice_issued,
  basis         text        NOT NULL CHECK (basis IN ('known_at_issue', 'known_now')),
  calc_version  text        NOT NULL,
  tax_total     integer     NOT NULL,
  total         integer     NOT NULL,
  calculated_at timestamptz NOT NULL,
  UNIQUE (id, invoice_no)
);

-- An adjustment row is written only after the business approves it (approval is outside the DB).
-- UNIQUE only blocks a second row with the same (invoice_no, adjustment_key);
-- it does not guarantee that the adjustment as a whole is right.
-- The composite FK keeps the recalculation and the adjustment on the same invoice.
CREATE TABLE invoice_adjustment (
  id               bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  invoice_no       text        NOT NULL REFERENCES invoice_issued,
  recalculation_id bigint      NOT NULL,
  adjustment_key   text        NOT NULL,
  amount           integer     NOT NULL,
  approved_at      timestamptz NOT NULL,
  FOREIGN KEY (recalculation_id, invoice_no) REFERENCES recalculation (id, invoice_no),
  UNIQUE (invoice_no, adjustment_key)
);
