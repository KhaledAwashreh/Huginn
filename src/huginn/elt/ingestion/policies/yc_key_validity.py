"""Read the expiry in the documented Algolia secured key format."""

import re
from base64 import b64decode
from datetime import UTC, datetime
from urllib.parse import parse_qs

_SIGNATURE = re.compile(rb"[0-9a-fA-F]{64}")


def yc_key_is_unexpired(key: str, now: datetime) -> bool:
    if not isinstance(key, str) or not 1 <= len(key) <= 4096 or now.utcoffset() is None:
        return False
    try:
        secured = b64decode(key, validate=True)
        if _SIGNATURE.fullmatch(secured[:64]) is None:
            return False
        restrictions = parse_qs(
            secured[64:].decode("ascii"),
            keep_blank_values=True,
            strict_parsing=True,
            errors="strict",
            max_num_fields=32,
        )
        expiries = restrictions.get("validUntil", [])
        if len(expiries) != 1:
            return False
        [expiry] = expiries
        if not expiry.isascii() or not expiry.isdecimal():
            return False
        return datetime.fromtimestamp(int(expiry), UTC) > now
    except ValueError, OverflowError, OSError:
        return False
