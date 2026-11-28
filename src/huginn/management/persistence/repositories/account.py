"""PostgreSQL account repository."""

from typing import Any
from uuid import UUID

from huginn.management.domain.entities.account import Account
from huginn.management.domain.value_objects.account import NewAccount
from huginn.management.domain.value_objects.account_role import AccountRole
from huginn.management.persistence.contracts.repositories.account import (
    AccountRepository,
)
from huginn.management.persistence.errors.database import IntegrityError
from huginn.management.persistence.repositories.common import PostgresIdentityRepository


class PostgresAccountRepository(PostgresIdentityRepository, AccountRepository):
    _columns = "id, username, password_hash, status, created_at, updated_at, role"

    @staticmethod
    def _map(row: tuple[Any, ...]) -> Account:
        return Account(*row[:-1], AccountRole(row[-1]))

    def get_by_id(self, account_id: UUID) -> Account | None:
        row = self._one(
            f"SELECT {self._columns} FROM operational.accounts WHERE id = %s",
            (account_id,),
        )
        return self._map(row) if row else None

    def get_by_id_for_update(self, account_id: UUID) -> Account | None:
        row = self._one(
            f"SELECT {self._columns} FROM operational.accounts WHERE id = %s FOR UPDATE",
            (account_id,),
        )
        return self._map(row) if row else None

    def get_by_normalized_username(self, username: str) -> Account | None:
        row = self._one(
            f"SELECT {self._columns} FROM operational.accounts "
            "WHERE lower(username) = lower(%s)",
            (username.strip(),),
        )
        return self._map(row) if row else None

    def get_by_google_subject(self, subject: str) -> Account | None:
        row = self._one(
            f"SELECT {self._columns} FROM operational.accounts WHERE google_subject = %s",
            (subject,),
        )
        return self._map(row) if row else None

    def has_google_subject(self, account_id: UUID) -> bool:
        return (
            self._one(
                "SELECT id FROM operational.accounts WHERE id = %s AND google_subject IS NOT NULL",
                (account_id,),
            )
            is not None
        )

    def link_google_subject(self, account_id: UUID, subject: str) -> bool:
        try:
            return (
                self._one(
                    "UPDATE operational.accounts SET google_subject = %s, updated_at = clock_timestamp() "
                    "WHERE id = %s AND google_subject IS NULL RETURNING id",
                    (subject, account_id),
                )
                is not None
            )
        except IntegrityError as exc:
            if exc.constraint_name != "accounts_google_subject_key":
                raise
            return False

    def get_by_email(self, email: str) -> Account | None:
        row = self._one(
            f"SELECT {self._columns} FROM operational.accounts WHERE id = ("
            "SELECT u.account_id FROM operational.users u "
            "WHERE lower(btrim(u.email)) = %s)",
            (email.strip().lower(),),
        )
        return self._map(row) if row else None

    def create(self, account: NewAccount) -> Account:
        try:
            row = self._write(
                "INSERT INTO operational.accounts (username, password_hash, status) "
                f"VALUES (%s, %s, %s) RETURNING {self._columns}",
                (account.username.strip(), account.password_hash, account.status),
            )
            return self._map(row)
        except IntegrityError as exc:
            raise self._translate(exc) from exc

    def set_status(self, account_id: UUID, status: str) -> Account | None:
        row = self._one(
            "UPDATE operational.accounts SET status = %s, updated_at = clock_timestamp() "
            f"WHERE id = %s RETURNING {self._columns}",
            (status, account_id),
        )
        return self._map(row) if row else None

    def set_password_hash(self, account_id: UUID, password_hash: str) -> Account | None:
        row = self._one(
            "UPDATE operational.accounts SET password_hash = %s, "
            f"updated_at = clock_timestamp() WHERE id = %s RETURNING {self._columns}",
            (password_hash, account_id),
        )
        return self._map(row) if row else None

    def set_role(self, account_id: UUID, role: AccountRole) -> Account | None:
        row = self._one(
            "UPDATE operational.accounts SET role = %s, "
            f"updated_at = clock_timestamp() WHERE id = %s RETURNING {self._columns}",
            (role.value, account_id),
        )
        return self._map(row) if row else None
