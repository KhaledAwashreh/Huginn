"""Google sign-in and explicit account connection endpoints."""

from hmac import compare_digest
from typing import Annotated
from urllib.parse import quote, unquote, urlsplit

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import RedirectResponse

from huginn.management.application.errors.errors import AuthenticationError
from huginn.management.presentation.api.dependencies.authentication import CsrfProtected
from huginn.management.presentation.api.dependencies.browser_origin import (
    require_same_origin_csrf_mutation,
)
from huginn.management.presentation.api.dependencies.services import Management
from huginn.management.presentation.api.openapi.responses import error_responses
from huginn.management.presentation.api.responses.google_sign_in import (
    GoogleLinkResponse,
    GoogleSignInStatus,
)
from huginn.management.presentation.api.routers.sessions import _set_session_cookie
from huginn.management.security.google_flow import (
    GOOGLE_FLOW_TTL_SECONDS,
    GoogleFlow,
    GoogleFlowCookie,
    google_flow_cookie_name,
)
from huginn.management.security.tokens import digest_token

router = APIRouter(
    prefix="/api/v1/auth/google", tags=["sessions"], responses=error_responses()
)


def _return_path(value: str) -> str:
    try:
        decoded = unquote(value, errors="strict")
        path = urlsplit(decoded)
        if (
            len(value) <= 512
            and decoded.startswith("/")
            and not decoded.startswith("//")
            and not path.netloc
            and not path.scheme
            and path.path.rstrip("/") != "/login"
            and chr(92) not in decoded
            and all(32 <= ord(character) != 127 for character in decoded)
        ):
            return quote(value, safe="/%?#=&:+@;,")
    except ValueError:
        pass
    return "/recommendations"


def _private(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"


def _begin(dependencies: Management, response: Response, flow: GoogleFlow) -> str:
    provider = dependencies.google_oauth
    secret = dependencies.config.google_client_secret
    if provider is None or secret is None:
        raise HTTPException(404, "Google sign-in is unavailable")
    response.set_cookie(
        google_flow_cookie_name(bool(dependencies.config.cookie_secure)),
        GoogleFlowCookie(secret).encode(flow),
        max_age=GOOGLE_FLOW_TTL_SECONDS,
        path="/",
        secure=bool(dependencies.config.cookie_secure),
        httponly=True,
        samesite="lax",
    )
    _private(response)
    return provider.authorization_url(
        state=flow.state, nonce=flow.nonce, verifier=flow.verifier
    )


@router.get("")
def google_status(
    request: Request, response: Response, dependencies: Management
) -> GoogleSignInStatus:
    _private(response)
    auth = dependencies.authentication_service
    enabled = dependencies.google_oauth is not None
    token = request.cookies.get(dependencies.config.cookie_name)
    session = auth.authenticate_session(token) if enabled and token else None
    return GoogleSignInStatus(
        enabled=enabled,
        linked=session is not None and auth.google_linked(session.principal.account_id),
    )


@router.get("/start", response_class=RedirectResponse, status_code=303)
def google_start(
    dependencies: Management, return_to: Annotated[str, Query(alias="return")] = ""
) -> RedirectResponse:
    response = RedirectResponse("/login", status_code=303)
    response.headers["Location"] = _begin(
        dependencies, response, GoogleFlow.start(return_path=_return_path(return_to))
    )
    return response


@router.post("/link", dependencies=[Depends(require_same_origin_csrf_mutation)])
def google_link(
    authenticated: CsrfProtected, response: Response, dependencies: Management
) -> GoogleLinkResponse:
    flow = GoogleFlow.start(digest_token(authenticated.token))
    return GoogleLinkResponse(authorization_url=_begin(dependencies, response, flow))


@router.get("/callback", response_class=RedirectResponse, status_code=303)
def google_callback(
    request: Request,
    dependencies: Management,
    state: str = "",
    code: str = "",
) -> RedirectResponse:
    provider = dependencies.google_oauth
    secret = dependencies.config.google_client_secret
    if provider is None or secret is None:
        raise HTTPException(404, "Google sign-in is unavailable")

    response = RedirectResponse("/login?google=failed", status_code=303)
    _private(response)
    response.delete_cookie(
        google_flow_cookie_name(bool(dependencies.config.cookie_secure)),
        path="/",
        secure=bool(dependencies.config.cookie_secure),
        httponly=True,
        samesite="lax",
    )
    try:
        flow = GoogleFlowCookie(secret).decode(
            request.cookies.get(
                google_flow_cookie_name(bool(dependencies.config.cookie_secure)), ""
            ),
            state,
        )
        if flow.session_digest is not None:
            response.headers["Location"] = "/profile?google=failed"
            token = request.cookies.get(dependencies.config.cookie_name)
            if token and not compare_digest(digest_token(token), flow.session_digest):
                return response
        if not code or len(code) > 4096:
            return response
        identity = provider.exchange(
            code=code, nonce=flow.nonce, verifier=flow.verifier
        )
        auth = dependencies.authentication_service
        if flow.session_digest is not None:
            auth.link_google(identity.subject, identity.email, flow.session_digest)
            response.headers["Location"] = "/profile?google=linked"
        else:
            issued = auth.login_google(identity.subject)
            _set_session_cookie(response, dependencies, issued.session_token)
            response.headers["Location"] = flow.return_path
    except AuthenticationError, ValueError:
        return response
    return response
