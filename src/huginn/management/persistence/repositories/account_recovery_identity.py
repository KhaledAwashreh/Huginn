"""PostgreSQL recovery identity repository."""

from datetime import datetime
from typing import Any
from uuid import UUID

from huginn.management.domain.entities.account_recovery_identity import (
    AccountRecoveryIdentity,
)
from huginn.management.persistence.contracts.repositories.account_recovery_identity import (
    AccountRecoveryIdentityRepository,
)
from huginn.management.persistence.errors.database import IntegrityError
from huginn.management.persistence.repositories.common import PostgresIdentityRepository
from huginn.management.persistence.row_models.account_recovery_identity import (
    AccountRecoveryIdentityRow,
)


class PostgresAccountRecoveryIdentityRepository(
    PostgresIdentityRepository, AccountRecoveryIdentityRepository
):
    """Persist account email verification state on the caller's transaction."""

    _columns = "account_id, verification_required, verified_at, created_at, updated_at"
    _row_fields = (
        "account_id",
        "verification_required",
        "verified_at",
        "created_at",
        "updated_at",
    )

    @classmethod
    def _map(cls, row: tuple[Any, ...]) -> AccountRecoveryIdentity:
        persisted = AccountRecoveryIdentityRow.model_validate(
            dict(zip(cls._row_fields, row, strict=True))
        )
        return AccountRecoveryIdentity(
            persisted.account_id,
            persisted.verification_required,
            persisted.verified_at,
            persisted.created_at,
            persisted.updated_at,
        )

    def get_by_account_id(self, account_id: UUID) -> AccountRecoveryIdentity | None:
        row = self._one(
            f"SELECT {self._columns} FROM operational.account_recovery_identity "
            "WHERE account_id = %s",
            (account_id,),
        )
        return self._map(row) if row else None

    def create(
        self, account_id: UUID, *, verification_required: bool
    ) -> AccountRecoveryIdentity:
        try:
            row = self._write(
                "INSERT INTO operational.account_recovery_identity "
                "(account_id, verification_required) "
                f"VALUES (%s, %s) RETURNING {self._columns}",
                (account_id, verification_required),
            )
        except IntegrityError as exc:
            raise self._translate(exc) from exc
        return self._map(row)

    def mark_verified(
        self, account_id: UUID, now: datetime
    ) -> AccountRecoveryIdentity | None:
        row = self._one(
            "UPDATE operational.account_recovery_identity SET "
            "verified_at = GREATEST(%s, clock_timestamp()), "
            "updated_at = GREATEST(%s, clock_timestamp()) "
            f"WHERE account_id = %s RETURNING {self._columns}",
            (now, now, account_id),
        )
        return self._map(row) if row else None
