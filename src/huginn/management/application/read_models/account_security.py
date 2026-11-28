"""Account security information for application queries."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AccountSecurity:
    email_verification_required: bool
    email_verified: bool
