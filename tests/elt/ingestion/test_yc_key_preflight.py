import base64
from datetime import UTC, datetime, timedelta

import pytest

from huginn.elt.ingestion.services.yc_key_preflight import resolve_yc_key

NOW = datetime(2026, 11, 29, tzinfo=UTC)


def _key(signature: str, *, expires_in: int = 3600) -> str:
    expires = int(NOW.timestamp()) + expires_in
    return base64.b64encode(f"{signature * 64}validUntil={expires}".encode()).decode()


class _Store:
    def __init__(self, current: str | None) -> None:
        self.current = current
        self.writes: list[str] = []

    def read(self) -> str | None:
        return self.current

    def write(self, key: str) -> None:
        self.writes.append(key)


def _unavailable() -> str:
    raise RuntimeError("Directory unavailable")


@pytest.mark.parametrize("changed", [True, False])
def test_checks_publication_on_every_pull_and_writes_only_a_valid_new_key(changed):
    stored = _key("a")
    published = _key("b") if changed else stored
    store = _Store(stored)
    checks: list[str] = []

    def fetch() -> str:
        checks.append("directory")
        return published

    def validate(key: str) -> bool:
        checks.append("validation")
        return key == published

    assert resolve_yc_key(store, fetch, validate, clock=lambda: NOW) == published
    assert checks == (["directory", "validation"] if changed else ["directory"])
    assert store.writes == ([published] if changed else [])


@pytest.mark.parametrize("fetch", [_unavailable, lambda: _key("b")])
def test_uses_the_unexpired_stored_key_when_publication_or_validation_fails(fetch):
    stored = _key("a")
    store = _Store(stored)

    assert (
        resolve_yc_key(store, fetch, lambda key: key == stored, clock=lambda: NOW)
        == stored
    )
    assert not store.writes


def test_reports_yc_failure_when_neither_key_is_usable():
    store = _Store(_key("a", expires_in=0))

    with pytest.raises(RuntimeError, match="YC key preflight"):
        resolve_yc_key(store, _unavailable, lambda _: False, clock=lambda: NOW)
    assert not store.writes


def test_initializes_empty_store_after_validating_the_published_key():
    latest = _key("a")
    store = _Store(None)

    assert (
        resolve_yc_key(store, lambda: latest, lambda _: True, clock=lambda: NOW)
        == latest
    )
    assert store.writes == [latest]


def test_reports_failure_when_the_unexpired_fallback_is_rejected():
    store = _Store(_key("a"))

    with pytest.raises(RuntimeError, match="YC key preflight"):
        resolve_yc_key(store, _unavailable, lambda _: False, clock=lambda: NOW)
    assert not store.writes


def test_falls_back_when_the_write_reports_failure_after_committing():
    stored = _key("a")
    published = _key("b")

    class FailedWrite(_Store):
        def write(self, key: str) -> None:
            self.current = key
            raise RuntimeError("Secret update outcome unknown")

    store = FailedWrite(stored)

    assert (
        resolve_yc_key(store, lambda: published, lambda _: True, clock=lambda: NOW)
        == stored
    )
    assert store.current == published


@pytest.mark.parametrize("has_fallback", [True, False])
def test_never_returns_a_key_that_expires_during_persistence(has_fallback):
    stored = _key("a") if has_fallback else None
    published = _key("b", expires_in=1)
    now = NOW

    class SlowWrite(_Store):
        def write(self, key: str) -> None:
            nonlocal now
            self.current = key
            now += timedelta(seconds=1)

    store = SlowWrite(stored)

    def resolve() -> str:
        return resolve_yc_key(
            store, lambda: published, lambda _: True, clock=lambda: now
        )

    if has_fallback:
        assert resolve() == stored
    else:
        with pytest.raises(RuntimeError, match="YC key preflight"):
            resolve()
    assert store.current == published
