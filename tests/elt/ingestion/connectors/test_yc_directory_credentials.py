from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Event, Thread
from time import monotonic
from types import SimpleNamespace

import pytest
from curl_cffi.requests.exceptions import RequestException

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

    def get(url, **options):
        requests_seen.append((url, options))
        if options["content_callback"](body) != len(body):
            raise RequestException("write aborted")
        return SimpleNamespace(
            status_code=status,
            headers={"Content-Type": "text/html", "Content-Encoding": encoding},
        )

    @contextmanager
    def session():
        yield SimpleNamespace(get=get)

    monkeypatch.setattr(connector.requests, "Session", session)
    return requests_seen


def test_reads_only_the_public_directory_over_verified_https(monkeypatch):
    requests_seen = _response(monkeypatch)
    assert connector.fetch_published_yc_key() == "published"
    [(url, options)] = requests_seen
    assert url == YC_DIRECTORY_URL
    assert options["allow_redirects"] is False
    assert options["verify"] is True
    assert options.get("stream", False) is False
    assert options["timeout"] == 12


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
        raise RequestException("sensitive-sentinel")

    closed = False

    @contextmanager
    def session():
        nonlocal closed
        try:
            yield SimpleNamespace(get=unavailable)
        finally:
            closed = True

    monkeypatch.setattr(connector.requests, "Session", session)
    with pytest.raises(RuntimeError, match="YC public directory") as error:
        connector.fetch_published_yc_key()
    assert "sensitive-sentinel" not in str(error.value)
    assert error.value.__suppress_context__
    assert closed


@pytest.mark.parametrize("slow_part", ["headers", "body"])
def test_total_deadline_cancels_a_trickling_response(monkeypatch, slow_part):
    closed = Event()
    stop = Event()
    header = b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n"
    content_length = f"Content-Length: {len(_page()) + 25}\r\n".encode()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            try:
                if slow_part == "headers":
                    self.wfile.write(header + content_length + b"X-Slow: ")
                else:
                    self.wfile.write(header + content_length + b"\r\n" + _page())
                for _ in range(25):
                    if stop.wait(0.05):
                        return
                    self.wfile.write(b"x")
                if slow_part == "headers":
                    self.wfile.write(b"\r\n\r\n" + _page() + b"x" * 25)
            except ConnectionError:
                closed.set()

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        monkeypatch.setattr(
            connector, "YC_DIRECTORY_URL", f"http://127.0.0.1:{server.server_port}"
        )
        monkeypatch.setattr(connector, "_DIRECTORY_TIMEOUT_SECONDS", 0.25)
        server.timeout = 2
        worker = Thread(target=server.handle_request)
        worker.start()
        try:
            started = monotonic()
            with pytest.raises(RuntimeError, match="YC public directory"):
                connector.fetch_published_yc_key()
            assert monotonic() - started < 1
            assert closed.wait(1)
        finally:
            stop.set()
            worker.join(2)
