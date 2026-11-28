"""Identify ownership conflicts before enabling email sign-in."""

from collections import defaultdict
from collections.abc import Iterable
from uuid import UUID

from huginn.management.application.read_models.account_email_candidate import (
    AccountEmailCandidate,
)

_FOUNDER_PLACEHOLDERS = {"khaled@huginn.local", "craig@huginn.local"}


def find_account_email_issues(
    candidates: Iterable[AccountEmailCandidate],
) -> dict[UUID, tuple[str, ...]]:
    issues: defaultdict[UUID, set[str]] = defaultdict(set)
    targets: defaultdict[str, set[UUID]] = defaultdict(set)
    for candidate in candidates:
        account_id = candidate.account_id
        target = candidate.sign_in_email
        if not candidate.has_user:
            issues[account_id].add("missing_user")
        if candidate.verification_required is None:
            issues[account_id].add("missing_recovery_identity")
        if target is None:
            issues[account_id].add("missing_or_invalid_sign_in_email")
            continue

        targets[target].add(account_id)
        if target in _FOUNDER_PLACEHOLDERS:
            issues[account_id].add("founder_placeholder")

    for owners in targets.values():
        if len(owners) > 1:
            for account_id in owners:
                issues[account_id].add("duplicate_candidate")
    return {account_id: tuple(sorted(found)) for account_id, found in issues.items()}
