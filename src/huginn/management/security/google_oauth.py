"""Google authorization-code exchange for server-side OpenID Connect."""

import base64
import hashlib
import json
import re
from dataclasses import dataclass, field
from secrets import compare_digest
from time import time
from urllib.parse import urlencode

import requests

_AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
_TOKEN_URL = "https://oauth2.googleapis.com/token"
_ISSUERS = ("https://accounts.google.com", "accounts.google.com")
_VERIFIER = re.compile(r"[A-Za-z0-9._~-]{43,128}")
_SEGMENT = re.compile(r"[A-Za-z0-9_-]+")
_SUBJECT = re.compile(r"[\x21-\x7e]{1,255}")
_EMAIL = re.compile(r"[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+")


@dataclass(frozen=True, slots=True)
class GoogleIdentity:
    subject: str = field(repr=False)
    email: str = field(repr=False)


def _base64url(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _json_segment(value: str) -> dict:
    data = json.loads(
        base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
    )
    if not isinstance(data, dict):
        raise ValueError
    return data


class GoogleOAuth:
    def __init__(self, client_id: str, client_secret: str, redirect_uri: str) -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._redirect_uri = redirect_uri

    def authorization_url(self, *, state: str, nonce: str, verifier: str) -> str:
        if (
            not isinstance(state, str)
            or not state
            or not isinstance(nonce, str)
            or not nonce
            or not isinstance(verifier, str)
            or not _VERIFIER.fullmatch(verifier)
        ):
            raise ValueError("Google sign-in could not be started")
        challenge = _base64url(hashlib.sha256(verifier.encode("ascii")).digest())
        query = urlencode(
            {
                "client_id": self._client_id,
                "response_type": "code",
                "redirect_uri": self._redirect_uri,
                "scope": "openid email",
                "state": state,
                "nonce": nonce,
                "code_challenge": challenge,
                "code_challenge_method": "S256",
            }
        )
        return f"{_AUTHORIZE_URL}?{query}"

    def exchange(self, *, code: str, nonce: str, verifier: str) -> GoogleIdentity:
        try:
            if (
                not isinstance(code, str)
                or not 1 <= len(code) <= 2048
                or not isinstance(nonce, str)
                or not nonce
                or not isinstance(verifier, str)
                or not _VERIFIER.fullmatch(verifier)
            ):
                raise ValueError
            with requests.Session() as session:
                session.trust_env = False
                response = session.post(
                    _TOKEN_URL,
                    data={
                        "client_id": self._client_id,
                        "client_secret": self._client_secret,
                        "code": code,
                        "code_verifier": verifier,
                        "grant_type": "authorization_code",
                        "redirect_uri": self._redirect_uri,
                    },
                    timeout=(3.05, 5),
                    allow_redirects=False,
                    verify=True,
                )
                if response.status_code != 200:
                    raise ValueError
                payload = response.json()
                if not isinstance(payload, dict):
                    raise ValueError
            return self._identity_from_direct_token_response(
                payload.get("id_token"), nonce
            )
        except requests.RequestException, ValueError:
            raise ValueError("Google sign-in could not be verified") from None

    def _identity_from_direct_token_response(
        self, token: object, nonce: str
    ) -> GoogleIdentity:
        # OIDC Core §3.1.3.7 permits TLS server validation for an ID token
        # obtained directly from the token endpoint during this exchange.
        if not isinstance(token, str) or len(token) > 8192:
            raise ValueError
        header, payload, signature = token.split(".")
        if any(not _SEGMENT.fullmatch(part) for part in (header, payload, signature)):
            raise ValueError
        if _json_segment(header).get("alg") != "RS256":
            raise ValueError

        claims = _json_segment(payload)
        expires = claims.get("exp")
        issued = claims.get("iat")
        claimed_nonce = claims.get("nonce")
        subject = claims.get("sub")
        email = claims.get("email")
        now = time()
        if (
            claims.get("iss") not in _ISSUERS
            or claims.get("aud") != self._client_id
            or claims.get("azp", self._client_id) != self._client_id
            or type(expires) is not int
            or type(issued) is not int
            or expires <= now
            or issued > now + 60
            or issued >= expires
            or not isinstance(claimed_nonce, str)
            or not compare_digest(claimed_nonce.encode(), nonce.encode())
            or not isinstance(subject, str)
            or _SUBJECT.fullmatch(subject) is None
            or not isinstance(email, str)
            or claims.get("email_verified") is not True
        ):
            raise ValueError
        email = email.strip().lower()
        if len(email) > 254 or _EMAIL.fullmatch(email) is None:
            raise ValueError
        return GoogleIdentity(subject, email)
