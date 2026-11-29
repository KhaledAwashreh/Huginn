from base64 import b64encode
from datetime import UTC, datetime

import pytest

from huginn.elt.ingestion.policies.yc_key_validity import yc_key_is_unexpired

NOW = datetime(2026, 11, 29, tzinfo=UTC)
EPOCH = int(NOW.timestamp())


def _key(restrictions: str, signature: str = "a" * 64) -> str:
    return b64encode(f"{signature}{restrictions}".encode()).decode()


def test_secured_key_expires_at_its_timestamp():
    assert yc_key_is_unexpired(_key(f"validUntil={EPOCH + 1}&tagFilters=fixture"), NOW)
    assert not yc_key_is_unexpired(_key(f"validUntil={EPOCH}"), NOW)
    assert not yc_key_is_unexpired(_key(f"validUntil={EPOCH - 1}"), NOW)


@pytest.mark.parametrize(
    "key",
    [
        "",
        "not a key",
        _key("tagFilters=fixture"),
        _key("validUntil="),
        _key("validUntil=99999999999999999999999"),
        _key("validUntil=always"),
        _key(f"validUntil={EPOCH + 1}&validUntil={EPOCH + 2}"),
        _key(f"validUntil={EPOCH + 1}", signature="not-a-signature"),
    ],
)
def test_rejects_keys_without_a_single_valid_secured_expiry(key):
    assert not yc_key_is_unexpired(key, NOW)


def test_rejects_a_naive_clock():
    assert not yc_key_is_unexpired(
        _key(f"validUntil={EPOCH + 1}"), NOW.replace(tzinfo=None)
    )
