-- Code written by Claude (AI). Idea and direction: Rubaiya.
-- Money is stored as whole cents, because SQLite would store 120.10 as a rounded float.

-- Rubaiya explains: A database is a set of tables, like pages in a notebook. One page is for
-- the letters, one for the problems, and one for what people decided.

CREATE TABLE IF NOT EXISTS batches (
    id            INTEGER PRIMARY KEY,
    created_at    TEXT NOT NULL,
    invoice_file  TEXT NOT NULL,
    order_file    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS invoices (
    id              INTEGER PRIMARY KEY,
    batch_id        INTEGER NOT NULL REFERENCES batches (id),
    line            INTEGER NOT NULL,
    number          TEXT NOT NULL,
    supplier        TEXT NOT NULL,
    po_number       TEXT NOT NULL,
    cents           INTEGER NOT NULL,
    currency        TEXT NOT NULL,
    -- A copy of the order as it was on that day. The order file may change later.
    order_supplier  TEXT,
    order_cents     INTEGER,
    order_currency  TEXT
);

CREATE TABLE IF NOT EXISTS findings (
    id          INTEGER PRIMARY KEY,
    invoice_id  INTEGER NOT NULL REFERENCES invoices (id),
    code        TEXT NOT NULL,
    message     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS row_issues (
    id        INTEGER PRIMARY KEY,
    batch_id  INTEGER NOT NULL REFERENCES batches (id),
    file      TEXT NOT NULL,
    line      INTEGER NOT NULL,
    message   TEXT NOT NULL
);

-- UNIQUE means one decision per invoice, even if two people press the button together.
CREATE TABLE IF NOT EXISTS decisions (
    id          INTEGER PRIMARY KEY,
    invoice_id  INTEGER NOT NULL UNIQUE REFERENCES invoices (id),
    verdict     TEXT NOT NULL CHECK (verdict IN ('approved', 'rejected')),
    reviewer    TEXT NOT NULL CHECK (length(trim(reviewer)) > 0),
    comment     TEXT NOT NULL CHECK (length(trim(comment)) > 0),
    decided_at  TEXT NOT NULL
);

-- A history that can be edited is not a history. The database refuses, not only the app.
-- Rubaiya explains: These two rules are like writing with a pen and not with a pencil. There is
-- no eraser. If you were wrong, everybody can see it, and that is why everybody can trust it.
CREATE TRIGGER IF NOT EXISTS decisions_no_update BEFORE UPDATE ON decisions
BEGIN SELECT RAISE(ABORT, 'decisions cannot be changed'); END;

CREATE TRIGGER IF NOT EXISTS decisions_no_delete BEFORE DELETE ON decisions
BEGIN SELECT RAISE(ABORT, 'decisions cannot be deleted'); END;
