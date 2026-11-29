import base64
import hashlib
import json
from urllib.parse import parse_qs, urlsplit

import pytest
import requests

from huginn.management.security.google_oauth import GoogleOAuth

_CLIENT = "test.apps.googleusercontent.com"
_REDIRECT = "http://localhost:5173/api/v1/sessions/google/callback"
_VERIFIER = "v" * 43
_NOW = 1_900_000_000
_CLAIMS = {
    "iss": "https://accounts.google.com",
    "aud": _CLIENT,
    "azp": _CLIENT,
    "exp": _NOW + 300,
    "iat": _NOW,
    "nonce": "browser-nonce",
    "sub": "10769150350006150715113082367",
    "email": " Person@Example.test ",
    "email_verified": True,
}


def _segment(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


def _token(claims) -> str:
    return ".".join(
        (
            _segment(b'{"alg":"RS256"}'),
            _segment(json.dumps(claims).encode()),
            _segment(b"signature"),
        )
    )


def _provider(monkeypatch, *, id_token=None, status=200, error=None):
    calls = []

    class Response:
        status_code = status

        def json(self):
            return {"id_token": id_token}

    class Session:
        trust_env = True

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def post(self, url, **kwargs):
            calls.append((self.trust_env, url, kwargs))
            if error is not None:
                raise error
            return Response()

    monkeypatch.setattr(
        "huginn.management.security.google_oauth.requests.Session", Session
    )
    monkeypatch.setattr("huginn.management.security.google_oauth.time", lambda: _NOW)
    return GoogleOAuth(_CLIENT, "server-secret", _REDIRECT), calls


def test_google_authorization_starts_a_bound_code_exchange():
    url = GoogleOAuth(_CLIENT, "server-secret", _REDIRECT).authorization_url(
        state="browser-state", nonce="browser-nonce", verifier=_VERIFIER
    )
    parsed = urlsplit(url)
    assert (parsed.scheme, parsed.netloc, parsed.path) == (
        "https",
        "accounts.google.com",
        "/o/oauth2/v2/auth",
    )
    assert parse_qs(parsed.query) == {
        "client_id": [_CLIENT],
        "response_type": ["code"],
        "redirect_uri": [_REDIRECT],
        "scope": ["openid email"],
        "state": ["browser-state"],
        "nonce": ["browser-nonce"],
        "code_challenge": [_segment(hashlib.sha256(_VERIFIER.encode()).digest())],
        "code_challenge_method": ["S256"],
    }
    assert "server-secret" not in url


def test_google_exchange_uses_fixed_direct_tls_endpoint_and_bound_nonce(monkeypatch):
    oauth, calls = _provider(monkeypatch, id_token=_token(_CLAIMS))
    identity = oauth.exchange(code="code", nonce="browser-nonce", verifier=_VERIFIER)
    assert identity.subject == _CLAIMS["sub"]
    assert identity.email == "person@example.test"
    assert calls == [
        (
            False,
            "https://oauth2.googleapis.com/token",
            {
                "data": {
                    "client_id": _CLIENT,
                    "client_secret": "server-secret",
                    "code": "code",
                    "code_verifier": _VERIFIER,
                    "grant_type": "authorization_code",
                    "redirect_uri": _REDIRECT,
                },
                "timeout": (3.05, 5),
                "allow_redirects": False,
                "verify": True,
            },
        )
    ]


@pytest.mark.parametrize(
    "change",
    [
        {"iss": "https://not-google.example.test"},
        {"aud": "another-client"},
        {"aud": [_CLIENT, "another-client"]},
        {"azp": "another-client"},
        {"exp": _NOW},
        {"iat": _NOW + 61},
        {"nonce": "another-browser"},
        {"nonce": None},
        {"sub": " "},
        {"email": "not-an-email"},
        {"email_verified": False},
        {"email_verified": "true"},
    ],
)
def test_google_exchange_rejects_invalid_claims(monkeypatch, change):
    oauth, _ = _provider(monkeypatch, id_token=_token(_CLAIMS | change))
    with pytest.raises(ValueError, match="Google sign-in could not be verified"):
        oauth.exchange(code="code", nonce="browser-nonce", verifier=_VERIFIER)


@pytest.mark.parametrize(
    ("status", "token", "error"),
    [
        (302, _token(_CLAIMS), None),
        (400, _token(_CLAIMS), None),
        (200, "malformed-token", None),
        (200, None, requests.Timeout("request contained server-secret")),
    ],
)
def test_google_exchange_fails_without_exposing_provider_details(
    monkeypatch, status, token, error
):
    oauth, _ = _provider(monkeypatch, id_token=token, status=status, error=error)
    with pytest.raises(ValueError) as caught:
        oauth.exchange(code="code", nonce="browser-nonce", verifier=_VERIFIER)
    assert str(caught.value) == "Google sign-in could not be verified"


def test_invalid_pkce_verifier_stops_exchange_before_network(monkeypatch):
    oauth, calls = _provider(monkeypatch)
    with pytest.raises(ValueError, match="Google sign-in could not be verified"):
        oauth.exchange(code="code", nonce="browser-nonce", verifier="short")
    assert calls == []
