"""Google sign-in responses."""

from pydantic import BaseModel


class GoogleSignInStatus(BaseModel):
    enabled: bool
    linked: bool


class GoogleLinkResponse(BaseModel):
    authorization_url: str
