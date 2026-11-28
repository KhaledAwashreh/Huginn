"""Authentication request bodies."""

from pydantic import Field

from huginn.management.presentation.api.requests.common import RequestModel


class LoginRequest(RequestModel):
    email: str = Field(min_length=1, max_length=254)
    password: str


class PasswordChangeRequest(RequestModel):
    current_password: str
    new_password: str
