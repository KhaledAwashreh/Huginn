"""Random proof material and digest storage per lifecycle design section 4."""

import base64
import hashlib
import re
import secrets
from typing import TypeGuard

_PROOF_PATTERN = re.compile(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)?")


def generate_lifecycle_proof() -> str:
    return secrets.token_urlsafe(32)


def is_lifecycle_proof(token: object) -> TypeGuard[str]:
    return (
        isinstance(token, str)
        and len(token) <= 1024
        and _PROOF_PATTERN.fullmatch(token) is not None
    )


def digest_lifecycle_proof(token: str) -> str:
    if not is_lifecycle_proof(token):
        raise ValueError("invalid lifecycle proof")
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def digest_lifecycle_destination(email: str) -> str:
    return hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()


def encode_lifecycle_replacement(nonce: str, email: str) -> str:
    encoded = base64.urlsafe_b64encode(email.encode("utf-8")).decode("ascii")
    return f"{nonce}.{encoded.rstrip('=')}"


def lifecycle_replacement_address(token: str) -> str | None:
    _, separator, encoded = token.partition(".")
    if not separator:
        return None
    try:
        padded = encoded + "=" * (-len(encoded) % 4)
        return base64.b64decode(padded, altchars=b"-_", validate=True).decode("utf-8")
    except ValueError as exc:
        raise ValueError("invalid lifecycle proof") from exc
