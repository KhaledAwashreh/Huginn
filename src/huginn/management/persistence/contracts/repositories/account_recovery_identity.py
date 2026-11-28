"""Recovery identity persistence contract; lifecycle design section 1."""

from datetime import datetime
from typing import Protocol
from uuid import UUID

from huginn.management.domain.entities.account_recovery_identity import (
    AccountRecoveryIdentity,
)


class AccountRecoveryIdentityRepository(Protocol):
    def get_by_account_id(self, account_id: UUID) -> AccountRecoveryIdentity | None: ...
    def create(
        self, account_id: UUID, *, verification_required: bool
    ) -> AccountRecoveryIdentity: ...
    def mark_verified(
        self, account_id: UUID, now: datetime
    ) -> AccountRecoveryIdentity | None: ...
