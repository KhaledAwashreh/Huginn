"""Email verification state bound to an Account."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from huginn.management.domain.errors.lifecycle import LifecycleProofError
from huginn.management.domain.value_objects.verification_state import (
    VerificationState,
)


def _require_aware(field_name: str, value: datetime) -> None:
    if (
        not isinstance(value, datetime)
        or value.tzinfo is None
        or value.utcoffset() is None
    ):
        raise LifecycleProofError(f"invalid lifecycle field: {field_name}")


@dataclass(frozen=True)
class AccountRecoveryIdentity:
    account_id: UUID
    verification_required: bool
    verified_at: datetime | None
    created_at: datetime
    updated_at: datetime

    def __post_init__(self) -> None:
        if not isinstance(self.account_id, UUID):
            raise LifecycleProofError("invalid lifecycle field: account_id")
        if type(self.verification_required) is not bool:
            raise LifecycleProofError("invalid lifecycle field: verification_required")
        _require_aware("created_at", self.created_at)
        _require_aware("updated_at", self.updated_at)
        if self.updated_at < self.created_at:
            raise LifecycleProofError("invalid lifecycle field: updated_at")

        if self.verified_at is not None:
            _require_aware("verified_at", self.verified_at)

    @property
    def verification_state(self) -> VerificationState:
        if self.verified_at is not None:
            return VerificationState.VERIFIED
        if self.verification_required:
            return VerificationState.PENDING
        return VerificationState.TRUSTED
