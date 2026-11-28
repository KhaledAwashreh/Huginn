from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import UUID, uuid4

import psycopg
import pytest
from pydantic import ValidationError

from huginn.management.domain.entities.account_lifecycle_proof import (
    AccountLifecycleProof,
)
from huginn.management.domain.errors.lifecycle import LifecycleProofError
from huginn.management.domain.value_objects.account import NewAccount
from huginn.management.domain.value_objects.proof_purpose import ProofPurpose
from huginn.management.persistence.database.client import PsycopgDatabaseSession
from huginn.management.persistence.repositories.account import PostgresAccountRepository
from huginn.management.persistence.repositories.account_lifecycle_proof import (
    PostgresAccountLifecycleProofRepository,
)
from huginn.management.persistence.repositories.account_recovery_identity import (
    PostgresAccountRecoveryIdentityRepository,
)
from tests.postgres_harness import provisioned_postgres


def _create_account(connection: psycopg.Connection) -> UUID:
    account = PostgresAccountRepository(PsycopgDatabaseSession(connection)).create(
        NewAccount(f"Lifecycle-{uuid4()}", "test-hash")
    )
    return account.id


def test_live_recovery_identity_repository_enrolls_and_verifies():
    with (
        provisioned_postgres("huginn_recovery_identity") as url,
        psycopg.connect(url) as connection,
    ):
        connection.execute("SAVEPOINT lifecycle_identity_repository")
        try:
            account_id = _create_account(connection)
            repository = PostgresAccountRecoveryIdentityRepository(
                PsycopgDatabaseSession(connection)
            )
            pending = repository.create(account_id, verification_required=True)
            assert repository.get_by_account_id(account_id) == pending
            assert pending.verified_at is None

            now = datetime.now(UTC)
            assert repository.mark_verified(uuid4(), now) is None
            verified = repository.mark_verified(account_id, now)

            assert verified is not None
            assert verified.verification_required
            assert verified.verified_at >= now
            assert repository.get_by_account_id(account_id) == verified
        finally:
            connection.execute("ROLLBACK TO SAVEPOINT lifecycle_identity_repository")
            connection.execute("RELEASE SAVEPOINT lifecycle_identity_repository")


def test_concurrent_email_updates_have_a_single_owner():
    with provisioned_postgres("huginn_email_claim_collision") as url:
        with psycopg.connect(url) as connection:
            owners = [_create_account(connection), _create_account(connection)]
            for owner in owners:
                connection.execute(
                    "INSERT INTO operational.users "
                    "(account_id, first_name, last_name, email, phone_number, country_of_residence) "
                    "VALUES (%s, 'Example', 'Owner', %s, '+970599000000', 'Palestine')",
                    (owner, f"{owner}@example.test"),
                )

        ready = Barrier(2)
        email = "concurrent@example.test"

        def claim(account_id, candidate):
            try:
                with psycopg.connect(url) as connection:
                    ready.wait(timeout=10)
                    connection.execute(
                        "UPDATE operational.users SET email=%s WHERE account_id=%s",
                        (candidate, account_id),
                    )
            except psycopg.errors.UniqueViolation:
                return False
            return True

        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(claim, owners[0], email)
            second = pool.submit(claim, owners[1], email.upper())
            assert sorted((first.result(), second.result())) == [False, True]

        with psycopg.connect(url) as connection:
            account = PostgresAccountRepository(PsycopgDatabaseSession(connection))
            assert account.get_by_email(email).id in owners


def test_live_proof_repository_replaces_by_purpose_and_consumes_once(
    management_database_url,
):
    with psycopg.connect(management_database_url) as connection:
        connection.execute("SAVEPOINT lifecycle_proof_repository")
        try:
            account_id = _create_account(connection)
            repository = PostgresAccountLifecycleProofRepository(
                PsycopgDatabaseSession(connection)
            )
            now = datetime.now(UTC)
            first = AccountLifecycleProof(
                uuid4(),
                account_id,
                "a" * 64,
                ProofPurpose.VERIFY_EMAIL,
                "e" * 64,
                now + timedelta(hours=1),
                None,
                False,
                now,
            )
            stored_first = repository.replace(first)

            reset = AccountLifecycleProof(
                uuid4(),
                account_id,
                "b" * 64,
                ProofPurpose.RESET_PASSWORD,
                "1" * 64,
                now + timedelta(minutes=30),
                None,
                False,
                now,
            )
            stored_reset = repository.replace(reset)

            replacement = AccountLifecycleProof(
                uuid4(),
                account_id,
                "c" * 64,
                ProofPurpose.VERIFY_EMAIL,
                "f" * 64,
                now + timedelta(hours=1),
                None,
                False,
                now,
            )
            stored_replacement = repository.replace(replacement)

            assert repository.get_by_digest("a" * 64).superseded
            assert repository.get_by_id(stored_replacement.id) == stored_replacement
            assert repository.get_by_digest("b" * 64) == stored_reset
            assert repository.get_by_digest("c" * 64) == stored_replacement
            assert (
                repository.get_active_for_account(
                    account_id, ProofPurpose.VERIFY_EMAIL, now
                )
                == stored_replacement
            )
            assert repository.consume(stored_replacement.id, now)
            assert (
                repository.get_active_for_account(
                    account_id, ProofPurpose.VERIFY_EMAIL, now
                )
                is None
            )
            assert not repository.consume(stored_replacement.id, now)
            assert not repository.consume(stored_first.id, now)

            repository.supersede_for_account(account_id, ProofPurpose.RESET_PASSWORD)
            assert repository.get_by_id(stored_reset.id).superseded
        finally:
            connection.execute("ROLLBACK TO SAVEPOINT lifecycle_proof_repository")
            connection.execute("RELEASE SAVEPOINT lifecycle_proof_repository")


def test_live_proof_consume_uses_database_clock_for_expired_proofs(
    management_database_url,
):
    with psycopg.connect(management_database_url) as connection:
        connection.execute("SAVEPOINT lifecycle_expired_proof")
        try:
            account_id = _create_account(connection)
            repository = PostgresAccountLifecycleProofRepository(
                PsycopgDatabaseSession(connection)
            )
            actual_now = datetime.now(UTC)
            created_at = actual_now - timedelta(minutes=2)
            expired = repository.replace(
                AccountLifecycleProof(
                    uuid4(),
                    account_id,
                    "d" * 64,
                    ProofPurpose.RESET_PASSWORD,
                    "2" * 64,
                    actual_now - timedelta(seconds=1),
                    None,
                    False,
                    created_at,
                )
            )

            assert not repository.consume(expired.id, actual_now - timedelta(hours=1))
        finally:
            connection.execute("ROLLBACK TO SAVEPOINT lifecycle_expired_proof")
            connection.execute("RELEASE SAVEPOINT lifecycle_expired_proof")


def test_lifecycle_repository_mappers_reject_invalid_persisted_rows():
    now = datetime.now(UTC)
    identity_row = (
        uuid4(),
        False,
        None,
        now,
        now,
    )
    proof_row = (
        uuid4(),
        uuid4(),
        "a" * 64,
        "not-a-purpose",
        "2" * 64,
        now + timedelta(hours=1),
        None,
        False,
        now,
    )

    with pytest.raises(ValidationError):
        PostgresAccountRecoveryIdentityRepository._map(
            (*identity_row[:1], "false", *identity_row[2:])
        )
    with pytest.raises(ValidationError):
        PostgresAccountLifecycleProofRepository._map(proof_row)


def test_lifecycle_proof_mapper_rejects_invalid_digest_from_storage():
    now = datetime.now(UTC)
    row = (
        uuid4(),
        uuid4(),
        "A" * 64,
        ProofPurpose.VERIFY_EMAIL.value,
        "2" * 64,
        now + timedelta(hours=1),
        None,
        False,
        now,
    )

    with pytest.raises(LifecycleProofError, match="token_digest"):
        PostgresAccountLifecycleProofRepository._map(row)
