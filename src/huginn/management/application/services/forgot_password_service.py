"""ForgotPassword use case; public-account-lifecycle design sections 1–4."""

from huginn.management.application.requests.forgot_password_request import (
    ForgotPasswordRequest,
)
from huginn.management.application.responses.forgot_password_response import (
    ForgotPasswordResponse,
)
from huginn.management.application.services.signup_service import _LifecycleOperations
from huginn.management.domain.services.identity_validation import normalized_email
from huginn.management.domain.value_objects.proof_purpose import ProofPurpose


class ForgotPasswordService(_LifecycleOperations):
    def execute(self, request: ForgotPasswordRequest) -> ForgotPasswordResponse:
        email = normalized_email(request.email)
        self._admit(request.client_ip, email=email)
        with self._uow_factory() as uow:
            located = self._active_user_for_email(uow, email)
            if located is not None:
                account, user = located
                identity = self._recovery_factory(uow).get_by_account_id(account.id)
                if identity is not None and identity.verified_at is not None:
                    self._queue(uow, account, ProofPurpose.RESET_PASSWORD, user.email)
            uow.commit()
        return ForgotPasswordResponse()
