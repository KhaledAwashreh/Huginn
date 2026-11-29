BEGIN;

ALTER TABLE operational.accounts ADD COLUMN IF NOT EXISTS google_subject TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS accounts_google_subject_key
    ON operational.accounts (google_subject);

COMMIT;
