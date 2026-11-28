"""Lifecycle additive upgrade and fresh-install parity on disposable PostgreSQL 16."""

from __future__ import annotations

from hashlib import sha256
from uuid import uuid4

import psycopg
import pytest

from tests.postgres_harness import SCHEMA_DIR, provisioned_postgres

_TABLES = (
    "account_recovery_identity",
    "account_lifecycle_proofs",
    "lifecycle_mail_outbox",
    "lifecycle_throttle",
)
_MIGRATION = SCHEMA_DIR / "operational-account-lifecycle.sql"
_LEGACY = """
CREATE SCHEMA operational;
CREATE TABLE operational.accounts (
    id UUID PRIMARY KEY,
    username TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX accounts_username_lower_key
    ON operational.accounts (lower(username));
CREATE TABLE operational.users (
    id UUID PRIMARY KEY,
    account_id UUID NOT NULL UNIQUE REFERENCES operational.accounts(id),
    email TEXT NOT NULL
);
"""
_LEGACY_LIFECYCLE = """
CREATE UNIQUE INDEX users_email_lower_key ON operational.users (lower(btrim(email)));
CREATE TABLE operational.account_recovery_identity (
    account_id UUID PRIMARY KEY REFERENCES operational.accounts (id),
    verification_required BOOLEAN NOT NULL,
    pending_email TEXT,
    verified_email TEXT,
    verified_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK ((verified_email IS NULL) = (verified_at IS NULL)),
    CHECK (NOT verification_required OR pending_email IS NOT NULL OR verified_email IS NOT NULL)
);
CREATE UNIQUE INDEX account_recovery_identity_email_lower_key
    ON operational.account_recovery_identity (lower(btrim(pending_email)));
CREATE UNIQUE INDEX account_recovery_identity_verified_email_lower_key
    ON operational.account_recovery_identity (lower(btrim(verified_email)));
CREATE FUNCTION operational.reserve_account_recovery_addresses()
RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RETURN NEW; END $$;
CREATE TRIGGER account_recovery_identity_reserve_addresses
    BEFORE INSERT OR UPDATE OF pending_email, verified_email ON operational.account_recovery_identity
    FOR EACH ROW EXECUTE FUNCTION operational.reserve_account_recovery_addresses();
CREATE TABLE operational.account_lifecycle_proofs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    account_id UUID NOT NULL REFERENCES operational.accounts (id),
    token_digest TEXT NOT NULL UNIQUE CHECK (token_digest ~ '^[0-9a-f]{64}$'),
    purpose TEXT NOT NULL CHECK (purpose IN ('verify_email', 'reset_password')),
    destination TEXT NOT NULL CHECK (destination <> '' AND destination !~ '(^[[:space:]])|([[:space:]]$)'),
    expires_at TIMESTAMPTZ NOT NULL,
    consumed_at TIMESTAMPTZ,
    superseded BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (id, account_id, purpose),
    CHECK (expires_at > created_at),
    CHECK (consumed_at IS NULL OR consumed_at >= created_at)
);
"""


def _shape(conn):
    columns = conn.execute(
        "SELECT table_name, column_name, data_type, is_nullable, column_default "
        "FROM information_schema.columns WHERE table_schema = 'operational' "
        "AND table_name = ANY(%s) ORDER BY table_name, ordinal_position",
        (list(_TABLES),),
    ).fetchall()
    constraints = conn.execute(
        "SELECT c.relname, pg_get_constraintdef(k.oid) "
        "FROM pg_constraint k JOIN pg_class c ON c.oid = k.conrelid "
        "JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE n.nspname = 'operational' AND c.relname = ANY(%s) "
        "ORDER BY c.relname, pg_get_constraintdef(k.oid)",
        (list(_TABLES),),
    ).fetchall()
    indexes = conn.execute(
        "SELECT tablename, indexdef FROM pg_indexes "
        "WHERE schemaname = 'operational' AND tablename = ANY(%s) "
        "ORDER BY tablename, indexname",
        (list(_TABLES),),
    ).fetchall()
    return columns, constraints, indexes


def test_lifecycle_migration_preserves_legacy_identity_and_pending_signup():
    with (
        provisioned_postgres("huginn_lifecycle_legacy", apply_schema=False) as url,
        psycopg.connect(url, autocommit=True) as conn,
    ):
        conn.execute(_LEGACY)
        active_id, disabled_id, pending_id = uuid4(), uuid4(), uuid4()
        for account_id, username, status in (
            (active_id, "TrustedOwner", "active"),
            (disabled_id, "DisabledOwner", "disabled"),
        ):
            conn.execute(
                "INSERT INTO operational.accounts "
                "(id, username, password_hash, status) VALUES (%s,%s,%s,%s)",
                (account_id, username, "existing-secret-hash", status),
            )
            conn.execute(
                "INSERT INTO operational.users (id, account_id, email) "
                "VALUES (%s,%s,%s)",
                (uuid4(), account_id, f"{username}@example.com"),
            )
        before = conn.execute(
            "SELECT * FROM operational.accounts ORDER BY username"
        ).fetchall()
        users_before = conn.execute(
            "SELECT * FROM operational.users ORDER BY id"
        ).fetchall()
        conn.execute(_MIGRATION.read_text())
        assert (
            conn.execute(
                "SELECT * FROM operational.accounts ORDER BY username"
            ).fetchall()
            == before
        )
        assert (
            conn.execute("SELECT * FROM operational.users ORDER BY id").fetchall()
            == users_before
        )
        assert (
            conn.execute(
                "SELECT verification_required, "
                "verified_at FROM operational.account_recovery_identity"
            ).fetchall()
            == [(False, None)] * 2
        )

        conn.execute(
            "INSERT INTO operational.accounts "
            "(id, username, password_hash, status) VALUES (%s,%s,%s,%s)",
            (pending_id, "PublicPending", "new-secret-hash", "active"),
        )
        # Fresh accounts must be explicit, never silently trusted by a trigger.
        assert (
            conn.execute(
                "SELECT 1 FROM operational.account_recovery_identity "
                "WHERE account_id = %s",
                (pending_id,),
            ).fetchone()
            is None
        )
        conn.execute(
            "INSERT INTO operational.account_recovery_identity "
            "(account_id, verification_required) VALUES (%s,true)",
            (pending_id,),
        )
        identity_before = conn.execute(
            "SELECT * FROM operational.account_recovery_identity ORDER BY account_id"
        ).fetchall()
        conn.execute(_MIGRATION.read_text())
        assert (
            conn.execute(
                "SELECT * FROM operational.account_recovery_identity ORDER BY account_id"
            ).fetchall()
            == identity_before
        )


def test_lifecycle_upgrade_matches_fresh_columns_constraints_and_indexes():
    with (
        provisioned_postgres("huginn_lifecycle_fresh") as fresh_url,
        provisioned_postgres(
            "huginn_lifecycle_upgrade", apply_schema=False
        ) as legacy_url,
        psycopg.connect(fresh_url, autocommit=True) as fresh,
        psycopg.connect(legacy_url, autocommit=True) as legacy,
    ):
        legacy.execute(_LEGACY)
        legacy.execute(_MIGRATION.read_text())
        fresh_shape = _shape(fresh)
        assert {row[0] for row in fresh_shape[0]} == set(_TABLES)
        assert _shape(legacy) == fresh_shape
        fresh.execute(_MIGRATION.read_text())
        assert _shape(fresh) == fresh_shape


def _legacy_account(conn, contact, *, verified=None, pending=None, required=False):
    account_id = uuid4()
    conn.execute(
        "INSERT INTO operational.accounts (id,username,password_hash,status) "
        "VALUES (%s,%s,'retained-hash','active')",
        (account_id, str(account_id)),
    )
    conn.execute(
        "INSERT INTO operational.users (id,account_id,email) VALUES (%s,%s,%s)",
        (uuid4(), account_id, contact),
    )
    conn.execute(
        "INSERT INTO operational.account_recovery_identity "
        "(account_id,verification_required,pending_email,verified_email,verified_at) "
        "VALUES (%s,%s,%s,%s,CASE WHEN %s::text IS NOT NULL THEN now() END)",
        (account_id, required, pending, verified, verified),
    )
    return account_id


def test_single_email_upgrade_preserves_verified_identity_and_matching_legacy_proofs():
    with (
        provisioned_postgres("huginn_email_cutover", apply_schema=False) as url,
        psycopg.connect(url, autocommit=True) as conn,
    ):
        conn.execute(_LEGACY + _LEGACY_LIFECYCLE)
        verified = _legacy_account(
            conn, "second@example.test", verified="First@Example.test"
        )
        signup = _legacy_account(
            conn, "first@example.test", pending="Second@Example.test", required=True
        )
        trusted = _legacy_account(
            conn, "Trusted@Example.test", pending="old-request@example.test"
        )

        for account_id, purpose, destination in (
            (verified, "reset_password", "First@Example.test"),
            (signup, "verify_email", "Second@Example.test"),
            (trusted, "verify_email", "old-request@example.test"),
        ):
            conn.execute(
                "INSERT INTO operational.account_lifecycle_proofs "
                "(account_id,token_digest,purpose,destination,expires_at) "
                "VALUES (%s,%s,%s,%s,now()+interval '1 day')",
                (
                    account_id,
                    sha256(account_id.bytes).hexdigest(),
                    purpose,
                    destination,
                ),
            )
        before_accounts = conn.execute(
            "SELECT * FROM operational.accounts ORDER BY id"
        ).fetchall()
        before_identity = conn.execute(
            "SELECT account_id,verification_required,verified_at,created_at,updated_at "
            "FROM operational.account_recovery_identity ORDER BY account_id"
        ).fetchall()
        before_proofs = conn.execute(
            "SELECT id,account_id,token_digest,purpose,expires_at,consumed_at,created_at "
            "FROM operational.account_lifecycle_proofs ORDER BY id"
        ).fetchall()

        conn.execute(_MIGRATION.read_text())
        conn.execute(_MIGRATION.read_text())
        assert dict(conn.execute("SELECT account_id,email FROM operational.users")) == {
            verified: "first@example.test",
            signup: "second@example.test",
            trusted: "Trusted@Example.test",
        }
        assert (
            conn.execute("SELECT * FROM operational.accounts ORDER BY id").fetchall()
            == before_accounts
        )
        assert (
            conn.execute(
                "SELECT * FROM operational.account_recovery_identity ORDER BY account_id"
            ).fetchall()
            == before_identity
        )
        assert (
            conn.execute(
                "SELECT id,account_id,token_digest,purpose,expires_at,consumed_at,created_at "
                "FROM operational.account_lifecycle_proofs ORDER BY id"
            ).fetchall()
            == before_proofs
        )
        assert {
            account_id: (digest, superseded)
            for account_id, digest, superseded in conn.execute(
                "SELECT account_id,destination_digest,superseded "
                "FROM operational.account_lifecycle_proofs"
            )
        } == {
            verified: (sha256(b"first@example.test").hexdigest(), False),
            signup: (sha256(b"second@example.test").hexdigest(), False),
            trusted: (sha256(b"old-request@example.test").hexdigest(), True),
        }
        assert conn.execute(
            "SELECT to_regprocedure('operational.reserve_account_recovery_addresses()'), "
            "to_regclass('operational.account_recovery_identity_email_lower_key'), "
            "to_regclass('operational.account_recovery_identity_verified_email_lower_key')"
        ).fetchone() == (None, None, None)
        columns, *_ = _shape(conn)
        assert not {"pending_email", "verified_email", "destination"} & {
            column[1] for column in columns
        }


def test_single_email_upgrade_refuses_a_verified_address_claimed_by_another_owner():
    with (
        provisioned_postgres(
            "huginn_email_cutover_conflict", apply_schema=False
        ) as url,
        psycopg.connect(url, autocommit=True) as conn,
    ):
        conn.execute(_LEGACY + _LEGACY_LIFECYCLE)
        _legacy_account(conn, "contact@example.test", verified="shared@example.test")
        _legacy_account(conn, "Shared@Example.test")
        before = conn.execute(
            "SELECT u.id,u.account_id,u.email,r.verified_email,r.verified_at "
            "FROM operational.users u JOIN operational.account_recovery_identity r "
            "ON r.account_id=u.account_id ORDER BY u.id"
        ).fetchall()
        with pytest.raises(
            psycopg.errors.RaiseException,
            match="Resolve case-insensitive contact and recovery email ownership explicitly",
        ):
            conn.execute(_MIGRATION.read_text())
        conn.execute("ROLLBACK")
        assert (
            conn.execute(
                "SELECT u.id,u.account_id,u.email,r.verified_email,r.verified_at "
                "FROM operational.users u JOIN operational.account_recovery_identity r "
                "ON r.account_id=u.account_id ORDER BY u.id"
            ).fetchall()
            == before
        )
        assert conn.execute(
            "SELECT to_regclass('operational.users_email_lower_key')"
        ).fetchone()[0]


def test_lifecycle_storage_enforces_binding_secret_scrubbing_and_claim_budget():
    with (
        provisioned_postgres("huginn_lifecycle_constraints") as url,
        psycopg.connect(url, autocommit=True) as conn,
    ):
        account_id, other_id, proof_id = uuid4(), uuid4(), uuid4()
        for identity in (account_id, other_id):
            conn.execute(
                "INSERT INTO operational.accounts (id,username,password_hash) "
                "VALUES (%s,%s,'hash')",
                (identity, str(identity)),
            )
        with pytest.raises(psycopg.errors.CheckViolation):
            conn.execute(
                "INSERT INTO operational.account_lifecycle_proofs "
                "(id,account_id,token_digest,purpose,destination_digest,expires_at) "
                "VALUES (%s,%s,%s,'verify_email','target@example.com',now()+interval '1 day')",
                (proof_id, account_id, "a" * 64),
            )
        conn.execute(
            "INSERT INTO operational.account_lifecycle_proofs "
            "(id,account_id,token_digest,purpose,destination_digest,expires_at) "
            "VALUES (%s,%s,%s,'verify_email',%s,now()+interval '1 day')",
            (proof_id, account_id, "a" * 64, sha256(b"target@example.com").hexdigest()),
        )
        insert_mail = (
            "INSERT INTO operational.lifecycle_mail_outbox "
            "(account_id,proof_id,purpose,encrypted_payload,attempt_count) "
            "VALUES (%s,%s,'verify_email',%s,%s) RETURNING id"
        )
        with pytest.raises(psycopg.errors.ForeignKeyViolation):
            conn.execute(insert_mail, (other_id, proof_id, b"encrypted", 0))
        with pytest.raises(psycopg.errors.CheckViolation):
            conn.execute(insert_mail, (account_id, proof_id, b"encrypted", 6))
        mail_id = conn.execute(
            insert_mail, (account_id, proof_id, b"encrypted", 0)
        ).fetchone()[0]
        with pytest.raises(psycopg.errors.CheckViolation):
            conn.execute(
                "UPDATE operational.lifecycle_mail_outbox SET state='claimed' WHERE id=%s",
                (mail_id,),
            )
        conn.execute(
            "UPDATE operational.lifecycle_mail_outbox SET state='claimed', "
            "attempt_count=5, claim_token=%s, claimed_at=now(), "
            "lease_until=now()+interval '120 seconds' WHERE id=%s",
            (uuid4(), mail_id),
        )
        with pytest.raises(psycopg.errors.CheckViolation):
            conn.execute(
                "UPDATE operational.lifecycle_mail_outbox SET attempt_count=6 WHERE id=%s",
                (mail_id,),
            )
        with pytest.raises(psycopg.errors.CheckViolation):
            conn.execute(
                "UPDATE operational.lifecycle_mail_outbox SET state='pending', "
                "claim_token=NULL, claimed_at=NULL, lease_until=NULL WHERE id=%s",
                (mail_id,),
            )
        with pytest.raises(psycopg.errors.CheckViolation):
            conn.execute(
                "UPDATE operational.lifecycle_mail_outbox SET state='sent' WHERE id=%s",
                (mail_id,),
            )
        conn.execute(
            "UPDATE operational.lifecycle_mail_outbox SET state='sent', "
            "encrypted_payload=NULL, sent_at=now(), "
            "claim_token=NULL, claimed_at=NULL, lease_until=NULL WHERE id=%s",
            (mail_id,),
        )
        with pytest.raises(psycopg.errors.CheckViolation):
            conn.execute(
                "UPDATE operational.lifecycle_mail_outbox SET "
                "failure_code='recipient=target@example.com' WHERE id=%s",
                (mail_id,),
            )
        with pytest.raises(psycopg.errors.CheckViolation):
            conn.execute(
                "INSERT INTO operational.lifecycle_throttle "
                "(scope,key_digest,window_started_at,request_count) "
                "VALUES ('receipt_username','plaintext-user',now(),1)"
            )


def test_duplicate_legacy_email_aborts_without_merging_or_verifying():
    with (
        provisioned_postgres(
            "huginn_email_duplicate_legacy", apply_schema=False
        ) as url,
        psycopg.connect(url, autocommit=True) as conn,
    ):
        conn.execute(_LEGACY)
        for email in ("Owner@example.test", "owner@EXAMPLE.test"):
            account_id = uuid4()
            conn.execute(
                "INSERT INTO operational.accounts (id,username,password_hash,status) VALUES (%s,%s,'hash','active')",
                (account_id, str(account_id)),
            )
            conn.execute(
                "INSERT INTO operational.users (id,account_id,email) VALUES (%s,%s,%s)",
                (uuid4(), account_id, email),
            )
        before = conn.execute("SELECT * FROM operational.users ORDER BY id").fetchall()
        with pytest.raises(
            psycopg.errors.RaiseException,
            match="Resolve case-insensitive contact and recovery email ownership explicitly",
        ):
            conn.execute(_MIGRATION.read_text())
        conn.execute("ROLLBACK")
        assert (
            conn.execute("SELECT * FROM operational.users ORDER BY id").fetchall()
            == before
        )
        assert (
            conn.execute(
                "SELECT to_regclass('operational.account_recovery_identity')"
            ).fetchone()[0]
            is None
        )
