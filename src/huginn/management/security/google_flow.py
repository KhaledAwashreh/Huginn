"""Short-lived browser state for Google's authorization-code callback."""

from __future__ import annotations

import json
from base64 import urlsafe_b64encode
from dataclasses import dataclass, field
from hashlib import sha256
from hmac import compare_digest
from secrets import token_urlsafe

from cryptography.fernet import Fernet, InvalidToken

GOOGLE_FLOW_TTL_SECONDS = 300
GOOGLE_CALLBACK_PATH = "/api/v1/auth/google/callback"


def google_flow_cookie_name(secure: bool) -> str:
    return "__Host-huginn_google_flow" if secure else "huginn_google_flow"


@dataclass(frozen=True, slots=True)
class GoogleFlow:
    state: str = field(repr=False)
    nonce: str = field(repr=False)
    verifier: str = field(repr=False)
    session_digest: str | None = field(repr=False)
    return_path: str

    @classmethod
    def start(
        cls, session_digest: str | None = None, *, return_path: str = "/recommendations"
    ) -> GoogleFlow:
        return cls(
            token_urlsafe(32),
            token_urlsafe(32),
            token_urlsafe(48),
            session_digest,
            return_path,
        )


class GoogleFlowCookie:
    def __init__(self, client_secret: str) -> None:
        material = sha256(b"huginn/google-flow/v1\0" + client_secret.encode()).digest()
        self._cipher = Fernet(urlsafe_b64encode(material))

    def encode(self, flow: GoogleFlow) -> str:
        payload = json.dumps(
            [
                flow.state,
                flow.nonce,
                flow.verifier,
                flow.session_digest,
                flow.return_path,
            ]
        )
        return self._cipher.encrypt(payload.encode()).decode()

    def decode(self, value: str, state: str) -> GoogleFlow:
        if not value or not state or not state.isascii() or len(value) > 4096:
            raise ValueError("Invalid Google sign-in state")
        try:
            flow = GoogleFlow(
                *json.loads(self._cipher.decrypt(value, ttl=GOOGLE_FLOW_TTL_SECONDS))
            )
        except (InvalidToken, ValueError, TypeError) as exc:
            raise ValueError("Invalid Google sign-in state") from exc
        if not compare_digest(flow.state, state):
            raise ValueError("Invalid Google sign-in state")
        return flow
