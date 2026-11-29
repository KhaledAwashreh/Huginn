from contextlib import contextmanager
from types import SimpleNamespace

import pytest
import requests

from huginn.elt.ingestion.connectors import yc_directory_credentials as connector
from huginn.elt.ingestion.constants.yc_directory import (
    YC_ALGOLIA_APP_ID,
    YC_DIRECTORY_URL,
)


def _page() -> bytes:
    return (
        '<script>window.AlgoliaOpts = {"app":"'
        + YC_ALGOLIA_APP_ID
        + '","key":"published"};</script>'
    ).encode()


def _response(monkeypatch, *, status=200, content=None, encoding="identity"):
    requests_seen = []
    body = _page() if content is None else content

    @contextmanager
    def get(url, **options):
        requests_seen.append((url, options))
        yield SimpleNamespace(
            status_code=status,
            headers={"Content-Type": "text/html", "Content-Encoding": encoding},
            iter_content=lambda **_: [body],
        )

    monkeypatch.setattr(connector.requests, "get", get)
    return requests_seen


def test_reads_only_the_public_directory_over_verified_https(monkeypatch):
    requests_seen = _response(monkeypatch)
    assert connector.fetch_published_yc_key() == "published"
    [(url, options)] = requests_seen
    assert url == YC_DIRECTORY_URL
    assert options["allow_redirects"] is False
    assert options["verify"] is True
    assert options["stream"] is True
    assert options["timeout"]


@pytest.mark.parametrize(
    "response",
    [
        {"status": 302},
        {"status": 403},
        {"encoding": "gzip"},
        {"content": b"not the directory"},
        {"content": b"x" * (2 * 1024 * 1024 + 1)},
    ],
)
def test_rejects_unexpected_responses_with_safe_errors(monkeypatch, response):
    _response(monkeypatch, **response)
    with pytest.raises(RuntimeError, match="YC public directory"):
        connector.fetch_published_yc_key()


def test_transport_failure_does_not_report_response_details(monkeypatch):
    def unavailable(*args, **kwargs):
        raise requests.Timeout("sensitive-sentinel")

    monkeypatch.setattr(connector.requests, "get", unavailable)
    with pytest.raises(RuntimeError, match="YC public directory") as error:
        connector.fetch_published_yc_key()
    assert "sensitive-sentinel" not in str(error.value)
    assert error.value.__suppress_context__
