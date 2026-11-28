"""ResendVerification use case; public-account-lifecycle design sections 1–4."""

from huginn.management.application.requests.resend_verification_request import (
    ResendVerificationRequest,
)
from huginn.management.application.responses.resend_verification_response import (
    ResendVerificationResponse,
)
from huginn.management.application.services.signup_service import _LifecycleOperations
from huginn.management.domain.services.identity_validation import normalized_email
from huginn.management.domain.value_objects.proof_purpose import ProofPurpose
from huginn.management.security.lifecycle_proofs import digest_lifecycle_destination


class ResendVerificationService(_LifecycleOperations):
    def execute(self, request: ResendVerificationRequest) -> ResendVerificationResponse:
        email = normalized_email(request.email)
        self._admit(request.client_ip, email=email)
        with self._uow_factory() as uow:
            located = self._active_user_for_email(uow, email)
            if located is not None:
                account, user = located
                identity = self._recovery_factory(uow).get_by_account_id(account.id)
                if identity is not None and identity.verified_at is None:
                    active = self._proofs_factory(uow).get_active_for_account(
                        account.id, ProofPurpose.VERIFY_EMAIL, self._now()
                    )
                    if (
                        active is None
                        or active.destination_digest
                        == digest_lifecycle_destination(user.email)
                    ):
                        self._queue(uow, account, ProofPurpose.VERIFY_EMAIL, user.email)
            uow.commit()
        return ResendVerificationResponse()
