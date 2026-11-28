"""EnrollRecoveryEmail use case; public-account-lifecycle design sections 1–4."""

from huginn.management.application.constants.lifecycle_policy import (
    MAIL_COOLDOWN_SECONDS,
)
from huginn.management.application.errors.lifecycle import (
    LifecycleConflictError,
    LifecycleRateLimitError,
)
from huginn.management.application.requests.enroll_recovery_email_request import (
    EnrollRecoveryEmailRequest,
)
from huginn.management.application.responses.enroll_recovery_email_response import (
    EnrollRecoveryEmailResponse,
)
from huginn.management.application.services.signup_service import _LifecycleOperations
from huginn.management.domain.errors.errors import ValidationDomainError
from huginn.management.domain.services.identity_validation import normalized_email
from huginn.management.domain.value_objects.proof_purpose import ProofPurpose
from huginn.management.security.passwords import Password, verify_password


class EnrollRecoveryEmailService(_LifecycleOperations):
    def execute(
        self, request: EnrollRecoveryEmailRequest
    ) -> EnrollRecoveryEmailResponse:
        replacement = (
            normalized_email(request.email) if request.email is not None else None
        )
        if replacement is not None:
            if len(replacement.encode("utf-8")) > 254:
                raise ValidationDomainError("invalid identity field: email")
            self._admit(request.client_ip, email=replacement)
        with self._uow_factory() as uow:
            account, user = self._owner(uow, request.principal)
            identity = self._identity(uow, account.id)
            if replacement is not None:
                try:
                    current = Password(request.current_password)
                except (TypeError, ValueError) as exc:
                    raise ValidationDomainError(
                        "Current password is incorrect"
                    ) from exc
                if not verify_password(current, account.password_hash):
                    raise ValidationDomainError("Current password is incorrect")
                if replacement == user.email.strip().lower():
                    raise LifecycleConflictError("Enter a different email address")
                if self._users_factory(uow).get_by_email(replacement) is not None:
                    raise LifecycleConflictError("That email address cannot be used")
            elif identity.verified_at is not None or identity.verification_required:
                raise LifecycleConflictError("Recovery email enrollment is unavailable")
            destination = replacement or normalized_email(user.email)
            queued = self._queue(
                uow,
                account,
                ProofPurpose.VERIFY_EMAIL,
                destination,
                replacement=replacement is not None,
            )
            if not queued and replacement is not None:
                raise LifecycleRateLimitError(
                    "Wait before requesting another verification link",
                    MAIL_COOLDOWN_SECONDS,
                )
            uow.commit()
        return EnrollRecoveryEmailResponse()
