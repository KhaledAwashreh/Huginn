from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import psycopg
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from huginn.management.app import create_account_administration_services, create_app
from huginn.management.application.commands.provisioning import ProvisionIdentity
from huginn.management.config import ManagementConfig
from huginn.management.security.encrypted_proof_cipher import EncryptedProofCipher
from huginn.management.security.lifecycle_proofs import digest_lifecycle_destination


def _settings(database_url):
    return ManagementConfig(
        database_url,
        environment="test",
        lifecycle_proof_key=Fernet.generate_key().decode(),
        web_origin="http://testserver",
    )


def _signup(email_stem):
    return {
        "password": "SignUp!12345",
        "first_name": "Ada",
        "last_name": "Lovelace",
        "email": f"{email_stem.lower()}@example.test",
        "phone_number": "+12025550123",
        "country_of_residence": "US",
    }


def _message(config, email, purpose):
    with psycopg.connect(config.database_url) as connection:
        payload = connection.execute(
            "SELECT o.encrypted_payload FROM operational.lifecycle_mail_outbox o JOIN operational.users u ON u.account_id=o.account_id WHERE u.email=%s AND o.purpose=%s ORDER BY o.created_at DESC LIMIT 1",
            (email, purpose),
        ).fetchone()[0]
    return EncryptedProofCipher(config.lifecycle_proof_key).decrypt(bytes(payload))


def test_public_signup_verification_login_contact_change_and_reset(
    management_database_url,
):
    config = _settings(management_database_url)
    username = f"Public-{uuid4()}"
    email = _signup(username)["email"]
    with TestClient(create_app(config)) as client:
        assert (
            client.post("/api/v1/accounts", json=_signup(username)).status_code == 202
        )
        assert (
            client.post(
                "/api/v1/sessions",
                json={"username": username, "password": "SignUp!12345"},
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/sessions", json={"email": email, "password": "SignUp!12345"}
            ).status_code
            == 401
        )
        message = _message(config, email, "verify_email")
        assert (
            client.get(
                "/api/v1/email-verifications", params={"token": message.token}
            ).status_code
            == 405
        )
        assert (
            client.post(
                "/api/v1/email-verifications", json={"token": message.token}
            ).status_code
            == 204
        )
        login = client.post(
            "/api/v1/sessions",
            json={"email": f"  {email.upper()}  ", "password": "SignUp!12345"},
        )
        assert login.status_code == 200
        csrf = login.json()["csrf_token"]
        security = client.get("/api/v1/me/account-security")
        assert security.status_code == 200
        assert security.json() == {
            "email_verification_required": True,
            "email_verified": True,
        }
        assert client.get("/api/v1/me").json()["email"] == email
        assert security.headers["cache-control"] == "no-store"
        assert (
            client.patch(
                "/api/v1/me",
                json={"email": "changed@example.test"},
                headers={"X-CSRF-Token": csrf},
            ).status_code
            == 409
        )
        assert (
            client.post(
                "/api/v1/sessions",
                json={"email": "changed@example.test", "password": "SignUp!12345"},
            ).status_code
            == 401
        )
        assert (
            client.post("/api/v1/password-resets", json={"email": email}).status_code
            == 202
        )
        reset = _message(config, email, "reset_password")
        assert reset.recipient == _signup(username)["email"]
        assert (
            client.post(
                "/api/v1/password-resets/complete",
                json={
                    "token": reset.token,
                    "new_password": "ResetNow!12345",
                },
            ).status_code
            == 204
        )
        assert client.get("/api/v1/sessions/current").status_code == 401
        assert (
            client.post(
                "/api/v1/password-resets/complete",
                json={"token": reset.token, "new_password": "OtherNow!12345"},
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/sessions",
                json={"email": email, "password": "ResetNow!12345"},
            ).status_code
            == 200
        )


def test_signup_generates_an_internal_handle_and_rejects_a_supplied_username(
    management_database_url,
):
    config = _settings(management_database_url)
    payload = _signup(f"Email-{uuid4()}")
    with TestClient(create_app(config), client=("192.0.2.24", 54321)) as client:
        rejected = client.post(
            "/api/v1/accounts", json=payload | {"username": "huginn-founder-primary"}
        )
        assert rejected.status_code == 422
        response = client.post("/api/v1/accounts", json=payload)
        assert response.status_code == 202
    with psycopg.connect(management_database_url) as connection:
        username, verified, destination_digest = connection.execute(
            "SELECT a.username, r.verified_at, p.destination_digest "
            "FROM operational.users u JOIN operational.accounts a ON a.id=u.account_id "
            "JOIN operational.account_recovery_identity r ON r.account_id=a.id "
            "JOIN operational.account_lifecycle_proofs p ON p.account_id=a.id "
            "WHERE u.email=%s",
            (payload["email"],),
        ).fetchone()
    assert username.startswith("account-")
    assert verified is None
    assert destination_digest == digest_lifecycle_destination(payload["email"])


def test_account_email_changes_only_after_verification(management_database_url):
    config = _settings(management_database_url)
    now = datetime.now(UTC)
    username = f"Change-{uuid4()}"
    signup = _signup(username)
    current_email = signup["email"]
    replacement = f"{uuid4()}@example.test"
    endpoint = "/api/v1/me/recovery-email-verifications"
    with TestClient(
        create_app(config, clock=lambda: now), client=("192.0.2.25", 54321)
    ) as client:
        assert client.post("/api/v1/accounts", json=signup).status_code == 202
        initial = _message(config, current_email, "verify_email")
        assert (
            client.post(
                "/api/v1/email-verifications", json={"token": initial.token}
            ).status_code
            == 204
        )
        credentials = {"email": current_email, "password": signup["password"]}
        login = client.post("/api/v1/sessions", json=credentials)
        assert login.status_code == 200
        csrf = {"X-CSRF-Token": login.json()["csrf_token"]}
        change = {"email": replacement, "current_password": signup["password"]}
        response = client.post(endpoint, headers=csrf, json=change)
        assert response.status_code == 429
        assert client.get("/api/v1/me").json()["email"] == current_email
        assert client.get("/api/v1/me/account-security").json() == {
            "email_verification_required": True,
            "email_verified": True,
        }
        assert _message(config, current_email, "verify_email") == initial
        now += timedelta(minutes=5)

        assert (
            client.post(
                endpoint,
                headers=csrf,
                json={**change, "current_password": "Wrong!123456"},
            ).status_code
            == 422
        )
        response = client.post(endpoint, headers=csrf, json=change)
        assert response.status_code == 202, response.text
        assert client.get("/api/v1/me").json()["email"] == current_email
        assert (
            client.post(
                "/api/v1/sessions", json={**credentials, "email": replacement}
            ).status_code
            == 401
        )
        assert client.post("/api/v1/sessions", json=credentials).status_code == 200
        assert (
            client.post(
                "/api/v1/password-resets", json={"email": current_email}
            ).status_code
            == 202
        )
        recovery = _message(config, current_email, "reset_password")
        assert recovery.recipient == current_email
        verification = _message(config, current_email, "verify_email")
        assert verification.recipient == replacement
        assert (
            client.post(
                "/api/v1/email-verifications", json={"token": verification.token}
            ).status_code
            == 204
        )

        assert client.get("/api/v1/me/account-security").json()["email_verified"]
        assert client.get("/api/v1/me").json()["email"] == replacement
        assert client.post("/api/v1/sessions", json=credentials).status_code == 401
        login = client.post(
            "/api/v1/sessions", json={**credentials, "email": replacement}
        )
        assert login.status_code == 200
        assert (
            client.post(
                "/api/v1/password-resets/complete",
                json={"token": recovery.token, "new_password": "OtherNow!12345"},
            ).status_code
            == 422
        )

        now += timedelta(minutes=5)
        csrf = {"X-CSRF-Token": login.json()["csrf_token"]}
        later_email = f"{uuid4()}@example.test"
        assert (
            client.post(
                endpoint, headers=csrf, json={**change, "email": later_email}
            ).status_code
            == 202
        )
        obsolete = _message(config, replacement, "verify_email")
        assert (
            client.patch(
                "/api/v1/me/password",
                headers=csrf,
                json={
                    "current_password": signup["password"],
                    "new_password": "Stronger!12345",
                },
            ).status_code
            == 204
        )
        assert (
            client.post(
                "/api/v1/email-verifications", json={"token": obsolete.token}
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/sessions",
                json={"email": replacement, "password": "Stronger!12345"},
            ).status_code
            == 200
        )
        assert client.get("/api/v1/me").json()["email"] == replacement


def test_lifecycle_receipts_validation_origin_and_proof_errors_are_safe(
    management_database_url, caplog
):
    config = _settings(management_database_url)
    username = f"Receipt-{uuid4()}"
    with TestClient(create_app(config)) as client:
        first = client.post("/api/v1/accounts", json=_signup(username))
        assert first.status_code == 202
        assert (
            client.post("/api/v1/accounts", json=_signup(username)).json()
            == first.json()
        )
        assert (
            client.post(
                "/api/v1/password-resets",
                json={"email": f"unknown-{uuid4()}@example.test"},
            ).json()
            == first.json()
        )
        rejected = client.post(
            "/api/v1/accounts",
            json=_signup(f"Reject-{uuid4()}") | {"role": "secret-role-override"},
        )
        assert rejected.status_code == 422
        assert "secret-role-override" not in rejected.text
        assert (
            client.post(
                "/api/v1/accounts",
                json=_signup(f"Cross-{uuid4()}"),
                headers={"Origin": "https://elsewhere.test"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/v1/email-verifications", json={"token": "private-bad-proof"}
            ).status_code
            == 422
        )
    assert "private-bad-proof" not in caplog.text
    assert "original@example.test" not in caplog.text


def test_missing_lifecycle_deployment_settings_are_safe_and_api_still_starts(
    management_database_url,
):
    with TestClient(create_app(ManagementConfig(management_database_url))) as client:
        assert client.get("/health").status_code == 200
        response = client.post(
            "/api/v1/accounts", json=_signup(f"Unconfigured-{uuid4()}")
        )
        assert response.status_code == 503
        assert "key" not in response.text.lower()
        assert response.json()["error"]["code"] == "service_unavailable"


def test_public_lifecycle_openapi_has_no_session_or_csrf_requirement():
    document = create_app(ManagementConfig("unused")).openapi()
    for path in (
        "/api/v1/accounts",
        "/api/v1/email-verifications",
        "/api/v1/email-verifications/resend",
        "/api/v1/password-resets",
        "/api/v1/password-resets/complete",
    ):
        assert not document["paths"][path]["post"].get("security")


def test_public_limits_are_persisted_generic_and_return_retry_after(
    management_database_url,
):
    config = replace(_settings(management_database_url), receipt_email_limit=2)
    username = f"Limited-{uuid4()}"
    with TestClient(create_app(config)) as client:
        assert (
            client.post("/api/v1/accounts", json=_signup(username)).status_code == 202
        )
        assert (
            client.post(
                "/api/v1/password-resets", json={"email": _signup(username)["email"]}
            ).status_code
            == 202
        )
        known = client.post(
            "/api/v1/password-resets", json={"email": _signup(username)["email"]}
        )
        assert known.status_code == 429
        assert int(known.headers["retry-after"]) >= 1
    with TestClient(create_app(config)) as other:
        assert (
            other.post(
                "/api/v1/email-verifications/resend",
                json={"email": _signup(username)["email"]},
            ).status_code
            == 429
        )
        absent = f"absent-{uuid4()}@example.test"
        for _ in range(2):
            assert (
                other.post(
                    "/api/v1/password-resets", json={"email": absent}
                ).status_code
                == 202
            )
        unknown = other.post("/api/v1/password-resets", json={"email": absent})
        assert unknown.status_code == 429
        assert unknown.json() == known.json()


def test_authenticated_initial_enrollment_is_csrf_protected_and_snapshot_bound(
    management_database_url,
):
    config = _settings(management_database_url)
    username = f"Trusted-{uuid4()}"
    create_account_administration_services(config).provisioning.provision(
        ProvisionIdentity(
            username,
            "Ada",
            "Lovelace",
            "trusted-original@example.test",
            "+12025550123",
            "US",
            None,
            "SignUp!12345",
        )
    )
    with TestClient(create_app(config)) as client:
        assert client.get("/api/v1/me/account-security").status_code == 401
        login = client.post(
            "/api/v1/sessions",
            json={"email": "trusted-original@example.test", "password": "SignUp!12345"},
        )
        assert login.status_code == 200
        headers = {"X-CSRF-Token": login.json()["csrf_token"]}
        assert (
            client.post("/api/v1/me/recovery-email-verifications", json={}).status_code
            == 403
        )
        assert (
            client.post(
                "/api/v1/me/recovery-email-verifications",
                json={"email": "replacement@example.test"},
                headers=headers,
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/me/recovery-email-verifications", json={}, headers=headers
            ).status_code
            == 202
        )
        message = _message(config, "trusted-original@example.test", "verify_email")
        assert (
            client.patch(
                "/api/v1/me",
                json={"email": "trusted-changed@example.test"},
                headers=headers,
            ).status_code
            == 409
        )
        assert (
            client.post(
                "/api/v1/email-verifications", json={"token": message.token}
            ).status_code
            == 204
        )
        assert (
            client.get("/api/v1/me").json()["email"] == "trusted-original@example.test"
        )
        assert client.get("/api/v1/me/account-security").json()["email_verified"]
        assert (
            client.post(
                "/api/v1/me/recovery-email-verifications", json={}, headers=headers
            ).status_code
            == 409
        )
