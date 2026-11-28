-- Explicit operator migration; boot never applies this file.
-- Run with ON_ERROR_STOP; this file owns its transaction, including backfill.
BEGIN;

-- Prevent account writes from racing the trusted legacy snapshot. New writers
-- must already create explicit recovery identity rows in their transaction.
LOCK TABLE operational.accounts IN SHARE ROW EXCLUSIVE MODE;

-- Public-account lifecycle storage. See openspec/changes/public-account-lifecycle/design.md.
CREATE TABLE IF NOT EXISTS operational.account_recovery_identity (
    account_id UUID PRIMARY KEY REFERENCES operational.accounts (id),
    verification_required BOOLEAN NOT NULL,
    verified_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

LOCK TABLE operational.users, operational.account_recovery_identity
    IN SHARE ROW EXCLUSIVE MODE;

-- Validate the final address mapping before replacing legacy contact addresses.
DO $$
DECLARE
    legacy_addresses BOOLEAN;
    conflicting_addresses BOOLEAN;
BEGIN
    SELECT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'operational' AND table_name = 'account_recovery_identity'
          AND column_name = 'verified_email'
    ) INTO legacy_addresses;

    IF legacy_addresses THEN
        IF EXISTS (
            SELECT 1
            FROM operational.account_recovery_identity r
            LEFT JOIN operational.users u ON u.account_id = r.account_id
            WHERE u.id IS NULL AND (r.verified_email IS NOT NULL OR r.verification_required)
        ) THEN
            RAISE EXCEPTION 'Account email ownership is incomplete. Resolve verified or verification-required accounts without a User before migration.';
        END IF;

        SELECT EXISTS (
            SELECT 1
            FROM operational.users u
            LEFT JOIN operational.account_recovery_identity r ON r.account_id = u.account_id
            GROUP BY lower(btrim(COALESCE(
                r.verified_email, CASE WHEN r.verification_required THEN r.pending_email END, u.email
            )))
            HAVING count(*) > 1
        ) INTO conflicting_addresses;
    ELSE
        SELECT EXISTS (
            SELECT 1 FROM operational.users
            GROUP BY lower(btrim(email)) HAVING count(*) > 1
        ) INTO conflicting_addresses;
    END IF;

    IF conflicting_addresses THEN
        RAISE EXCEPTION 'Duplicate account emails prevent migration. Resolve case-insensitive contact and recovery email ownership explicitly, then rerun. No rows were merged, deleted, or verified.';
    END IF;

    IF legacy_addresses THEN
        -- Immediate uniqueness would reject swaps even when the final mapping is unique.
        DROP INDEX IF EXISTS operational.users_email_lower_key;
        WITH account_addresses AS (
            SELECT account_id, lower(btrim(COALESCE(
                verified_email, CASE WHEN verification_required THEN pending_email END
            ))) AS email
            FROM operational.account_recovery_identity
        )
        UPDATE operational.users u SET email = a.email
        FROM account_addresses a
        WHERE u.account_id = a.account_id AND a.email IS NOT NULL AND u.email <> a.email;

        DROP TRIGGER IF EXISTS account_recovery_identity_reserve_addresses
            ON operational.account_recovery_identity;
        DROP FUNCTION IF EXISTS operational.reserve_account_recovery_addresses();
        ALTER TABLE operational.account_recovery_identity
            DROP COLUMN pending_email,
            DROP COLUMN verified_email;
    END IF;
END $$;
CREATE UNIQUE INDEX IF NOT EXISTS users_email_lower_key
    ON operational.users (lower(btrim(email)));

CREATE TABLE IF NOT EXISTS operational.account_lifecycle_proofs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    account_id UUID NOT NULL REFERENCES operational.accounts (id),
    token_digest TEXT NOT NULL UNIQUE CHECK (token_digest ~ '^[0-9a-f]{64}$'),
    purpose TEXT NOT NULL CHECK (purpose IN ('verify_email', 'reset_password')),
    expires_at TIMESTAMPTZ NOT NULL,
    consumed_at TIMESTAMPTZ,
    superseded BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    destination_digest TEXT NOT NULL CHECK (destination_digest ~ '^[0-9a-f]{64}$'),
    UNIQUE (id, account_id, purpose),
    CHECK (expires_at > created_at),
    CHECK (consumed_at IS NULL OR consumed_at >= created_at)
);

-- Keep compatible old links usable and retire links to addresses the account no longer uses.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'operational' AND table_name = 'account_lifecycle_proofs'
          AND column_name = 'destination'
    ) THEN
        ALTER TABLE operational.account_lifecycle_proofs ADD COLUMN destination_digest TEXT;
        UPDATE operational.account_lifecycle_proofs p SET
            destination_digest = encode(sha256(convert_to(lower(btrim(p.destination)), 'UTF8')), 'hex'),
            superseded = p.superseded OR (
                p.consumed_at IS NULL AND p.expires_at > now() AND NOT EXISTS (
                    SELECT 1 FROM operational.users u
                    WHERE u.account_id = p.account_id
                      AND lower(btrim(u.email)) = lower(btrim(p.destination))
                )
            );
        ALTER TABLE operational.account_lifecycle_proofs
            ALTER COLUMN destination_digest SET NOT NULL,
            ADD CONSTRAINT account_lifecycle_proofs_destination_digest_check
                CHECK (destination_digest ~ '^[0-9a-f]{64}$'),
            DROP COLUMN destination;
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS account_lifecycle_proofs_account_purpose_idx
    ON operational.account_lifecycle_proofs (account_id, purpose, created_at);

-- The authenticated ciphertext envelope holds both recipient snapshot and token.
-- Terminal rows retain safe metadata only; claim ownership fences stale settlement.
CREATE TABLE IF NOT EXISTS operational.lifecycle_mail_outbox (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    account_id UUID NOT NULL REFERENCES operational.accounts (id),
    proof_id UUID NOT NULL,
    purpose TEXT NOT NULL CHECK (purpose IN ('verify_email', 'reset_password')),
    encrypted_payload BYTEA,
    attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count BETWEEN 0 AND 5),
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    state TEXT NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'claimed', 'sent', 'failed', 'suppressed')),
    failure_code TEXT CHECK (failure_code IN (
        'transport_unavailable', 'attempts_exhausted', 'obsolete_proof',
        'expired_proof', 'invalid_payload'
    )),
    claim_token UUID,
    claimed_at TIMESTAMPTZ,
    lease_until TIMESTAMPTZ,
    sent_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (proof_id, account_id, purpose)
        REFERENCES operational.account_lifecycle_proofs (id, account_id, purpose),
    CHECK (
        (state IN ('pending', 'claimed') AND encrypted_payload IS NOT NULL AND octet_length(encrypted_payload) > 0)
        OR (state IN ('sent', 'failed', 'suppressed') AND encrypted_payload IS NULL)
    ),
    CHECK (
        (state = 'claimed' AND claim_token IS NOT NULL AND claimed_at IS NOT NULL
            AND lease_until IS NOT NULL AND lease_until > claimed_at AND attempt_count > 0)
        OR (state <> 'claimed' AND claim_token IS NULL AND claimed_at IS NULL AND lease_until IS NULL)
    ),
    CHECK ((state = 'sent') = (sent_at IS NOT NULL)),
    CHECK (state <> 'pending' OR attempt_count < 5)
);

CREATE INDEX IF NOT EXISTS lifecycle_mail_outbox_due_idx
    ON operational.lifecycle_mail_outbox (next_attempt_at, id) WHERE state = 'pending';
CREATE INDEX IF NOT EXISTS lifecycle_mail_outbox_lease_idx
    ON operational.lifecycle_mail_outbox (lease_until, id) WHERE state = 'claimed';
CREATE INDEX IF NOT EXISTS lifecycle_mail_outbox_account_created_idx
    ON operational.lifecycle_mail_outbox (account_id, created_at);

-- Digests only: public throttling never persists a submitted username or raw IP.
CREATE TABLE IF NOT EXISTS operational.lifecycle_throttle (
    scope TEXT NOT NULL CHECK (scope IN ('receipt_username', 'receipt_email', 'receipt_ip', 'proof_ip')),
    key_digest TEXT NOT NULL CHECK (key_digest ~ '^[0-9a-f]{64}$'),
    window_started_at TIMESTAMPTZ NOT NULL,
    request_count INTEGER NOT NULL CHECK (request_count >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (scope, key_digest)
);

-- Extend the old scope constraint without discarding throttle history.
ALTER TABLE operational.lifecycle_throttle DROP CONSTRAINT IF EXISTS lifecycle_throttle_scope_check;
ALTER TABLE operational.lifecycle_throttle ADD CONSTRAINT lifecycle_throttle_scope_check
    CHECK (scope IN ('receipt_username', 'receipt_email', 'receipt_ip', 'proof_ip'));

-- Never infer recovery ownership from contact email, or overwrite public rows.
INSERT INTO operational.account_recovery_identity (account_id, verification_required)
SELECT id, false FROM operational.accounts
ON CONFLICT (account_id) DO NOTHING;

COMMIT;
