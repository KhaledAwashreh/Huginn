"""AccountSecurityResponse HTTP projection."""

from huginn.management.presentation.api.responses.common import ResponseModel


class AccountSecurityResponse(ResponseModel):
    email_verification_required: bool
    email_verified: bool
