"""Identity fields needed for the account email cutover audit."""

from dataclasses import dataclass, field
from uuid import UUID

from huginn.management.domain.errors.errors import ValidationDomainError
from huginn.management.domain.services.identity_validation import normalized_email


@dataclass(frozen=True, slots=True)
class AccountEmailCandidate:
    account_id: UUID
    has_user: bool
    verification_required: bool | None
    email: str | None = field(repr=False)

    @property
    def sign_in_email(self) -> str | None:
        try:
            return normalized_email(self.email)
        except ValidationDomainError:
            return None
