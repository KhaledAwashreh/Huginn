"""Read the browser-published search configuration from the YC directory."""

from curl_cffi import requests
from curl_cffi.curl import CURL_WRITEFUNC_ERROR
from curl_cffi.requests.exceptions import RequestException

from huginn.elt.ingestion.constants.yc_directory import (
    YC_ALGOLIA_APP_ID,
    YC_DIRECTORY_URL,
)
from huginn.elt.ingestion.normalizers.yc_directory_credentials import (
    parse_published_yc_key,
)

_MAX_DIRECTORY_BYTES = 2 * 1024 * 1024
_DIRECTORY_TIMEOUT_SECONDS = 12


def fetch_published_yc_key() -> str:
    body = bytearray()

    def collect(chunk: bytes) -> int:
        if len(body) + len(chunk) > _MAX_DIRECTORY_BYTES:
            return CURL_WRITEFUNC_ERROR
        body.extend(chunk)
        return len(chunk)

    try:
        with requests.Session() as session:
            # A non-streamed curl request applies the timeout to the whole transfer.
            response = session.get(
                YC_DIRECTORY_URL,
                headers={"Accept-Encoding": "identity"},
                accept_encoding=None,
                timeout=_DIRECTORY_TIMEOUT_SECONDS,
                allow_redirects=False,
                verify=True,
                content_callback=collect,
            )
        media_type = response.headers.get("Content-Type", "").split(";", 1)[0]
        content_encoding = response.headers.get("Content-Encoding", "identity")
        if (
            response.status_code != 200
            or media_type.strip().lower() != "text/html"
            or content_encoding.strip().lower() != "identity"
        ):
            raise RuntimeError("YC public directory returned an unexpected response")
        return parse_published_yc_key(
            body.decode("utf-8"), expected_app=YC_ALGOLIA_APP_ID
        )
    except RequestException, ValueError:
        raise RuntimeError("YC public directory key is unavailable") from None
