"""Strict persisted row shape for an account recovery identity."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class AccountRecoveryIdentityRow(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)

    account_id: UUID
    verification_required: bool
    verified_at: datetime | None
    created_at: datetime
    updated_at: datetime
