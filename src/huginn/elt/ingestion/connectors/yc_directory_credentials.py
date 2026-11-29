"""Read the browser-published search configuration from the YC directory."""

from time import monotonic

import requests

from huginn.elt.ingestion.constants.yc_directory import (
    YC_ALGOLIA_APP_ID,
    YC_DIRECTORY_URL,
)
from huginn.elt.ingestion.normalizers.yc_directory_credentials import (
    parse_published_yc_key,
)

_MAX_DIRECTORY_BYTES = 2 * 1024 * 1024
_IO_TIMEOUT_SECONDS = 5
_DIRECTORY_READ_SECONDS = 12


def fetch_published_yc_key() -> str:
    deadline = monotonic() + _DIRECTORY_READ_SECONDS
    try:
        with requests.get(
            YC_DIRECTORY_URL,
            headers={"Accept-Encoding": "identity"},
            timeout=(_IO_TIMEOUT_SECONDS, _IO_TIMEOUT_SECONDS),
            stream=True,
            allow_redirects=False,
            verify=True,
        ) as response:
            media_type = response.headers.get("Content-Type", "").split(";", 1)[0]
            content_encoding = response.headers.get("Content-Encoding", "identity")
            if (
                response.status_code != 200
                or media_type.strip().lower() != "text/html"
                or content_encoding.strip().lower() != "identity"
            ):
                raise RuntimeError(
                    "YC public directory returned an unexpected response"
                )

            body = bytearray()
            for chunk in response.iter_content(chunk_size=16 * 1024):
                if (
                    monotonic() > deadline
                    or len(body) + len(chunk) > _MAX_DIRECTORY_BYTES
                ):
                    raise RuntimeError("YC public directory exceeded its read limits")
                body.extend(chunk)
        return parse_published_yc_key(
            body.decode("utf-8"), expected_app=YC_ALGOLIA_APP_ID
        )
    except requests.RequestException, ValueError:
        raise RuntimeError("YC public directory key is unavailable") from None
