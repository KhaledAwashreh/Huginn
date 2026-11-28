"""Owner-controlled Account lifecycle use cases."""

from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID

from huginn.management.domain.entities.account import AccountStatus
from huginn.management.domain.errors.errors import (
    NotFoundError,
    ValidationDomainError,
)
from huginn.management.domain.value_objects.proof_purpose import ProofPurpose
from huginn.management.persistence.contracts.repositories.account import (
    AccountRepository,
)
from huginn.management.persistence.contracts.repositories.account_lifecycle_proof import (
    AccountLifecycleProofRepository,
)
from huginn.management.persistence.contracts.repositories.account_recovery_identity import (
    AccountRecoveryIdentityRepository,
)
from huginn.management.persistence.contracts.repositories.session import (
    SessionRepository,
)
from huginn.management.persistence.contracts.unit_of_work import UnitOfWorkProtocol
from huginn.management.security.passwords import Password, hash_password


class AccountAdminService:
    def __init__(
        self,
        unit_of_work_factory: Callable[[], UnitOfWorkProtocol],
        *,
        accounts_factory: Callable[[UnitOfWorkProtocol], AccountRepository],
        recovery_identities_factory: Callable[
            [UnitOfWorkProtocol], AccountRecoveryIdentityRepository
        ],
        proofs_factory: Callable[[UnitOfWorkProtocol], AccountLifecycleProofRepository],
        sessions_factory: Callable[[UnitOfWorkProtocol], SessionRepository],
        clock: Callable[[], datetime] | None = None,
        hash_password_fn: Callable[[Password], str] | None = None,
    ) -> None:
        self._uow_factory = unit_of_work_factory
        self._accounts_factory = accounts_factory
        self._recovery_identities_factory = recovery_identities_factory
        self._proofs_factory = proofs_factory
        self._sessions_factory = sessions_factory
        self._clock = clock or (lambda: datetime.now(UTC))
        self._hash_password = hash_password_fn or hash_password

    def set_status(self, account_id: UUID, status: AccountStatus) -> None:
        if status not in {"active", "disabled"}:
            raise ValidationDomainError("invalid account status")
        with self._uow_factory() as uow:
            accounts = self._accounts_factory(uow)
            if accounts.set_status(account_id, status) is None:
                raise NotFoundError("account not found")
            if status == "disabled":
                self._sessions_factory(uow).revoke_for_account(account_id, self._now())
            uow.commit()

    def reset_password(self, account_id: UUID, password: str) -> None:
        try:
            secret = Password(password)
        except (TypeError, ValueError) as exc:
            raise ValidationDomainError("invalid identity field: password") from exc
        with self._uow_factory() as uow:
            accounts = self._accounts_factory(uow)
            if (
                accounts.set_password_hash(account_id, self._hash_password(secret))
                is None
            ):
                raise NotFoundError("account not found")
            identity = self._recovery_identities_factory(uow).get_by_account_id(
                account_id
            )
            if identity is not None and (
                identity.verified_at is not None or not identity.verification_required
            ):
                self._proofs_factory(uow).supersede_for_account(
                    account_id, ProofPurpose.VERIFY_EMAIL
                )
            self._sessions_factory(uow).revoke_for_account(account_id, self._now())
            uow.commit()

    def _now(self) -> datetime:
        now = self._clock()
        if now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("account administration clock must be timezone-aware")
        return now.astimezone(UTC)
