import re
from collections import Counter
from typing import Any

_SHARED_HOSTS = frozenset(
    {"linkedin.com", "instagram.com", "venturekick.ch", "apps.apple.com"}
)


def is_shared_platform_host(host: str | None) -> bool:
    return bool(
        host
        and any(
            host == shared or host.endswith(f".{shared}") for shared in _SHARED_HOSTS
        )
    )


def normalized_name_tokens(name: str | None) -> frozenset[str]:
    return frozenset(re.findall(r"[a-z0-9]+", (name or "").casefold()))


def names_compatible(source_name: str | None, candidate_name: str | None) -> bool:
    source_tokens = normalized_name_tokens(source_name)
    candidate_tokens = normalized_name_tokens(candidate_name)
    return bool(
        source_tokens and candidate_tokens and source_tokens == candidate_tokens
    )


def has_name_lead(source_name: str | None, candidate_name: str | None) -> bool:
    source_tokens = normalized_name_tokens(source_name)
    candidate_tokens = normalized_name_tokens(candidate_name)
    return any(len(token) >= 3 for token in source_tokens & candidate_tokens)


def identity_outcome(host: str | None, candidate_domains: list[str]) -> str:
    if not host:
        return "unresolved"
    matches = [
        domain
        for domain in candidate_domains
        if domain.lower().removeprefix("www.") == host
    ]
    if len(matches) == 1:
        return "proposed_existing_link"
    if len(matches) > 1:
        return "ambiguous"
    return "unverified_no_hit"


def summarize_identity(rows: list[dict[str, Any]]) -> dict[str, int]:
    counts = Counter(str(row.get("outcome", "unresolved")) for row in rows)
    return dict(sorted(counts.items()))
