from fastapi.testclient import TestClient

from huginn.management.app import create_app
from huginn.management.config import ManagementConfig


def test_google_sign_in_is_disabled_without_credentials():
    with TestClient(create_app(ManagementConfig("unused"))) as client:
        assert client.get("/api/v1/auth/google").json() == {
            "enabled": False,
            "linked": False,
        }
        assert client.get("/api/v1/auth/google/start").status_code == 404


def test_google_connect_requires_session_and_callback_state_then_issues_normal_session(
    management_database_url,
):
    from types import SimpleNamespace
    from urllib.parse import parse_qs, urlencode, urlsplit
    from uuid import uuid4

    import psycopg

    from huginn.management.app import create_account_administration_services
    from huginn.management.application.commands.provisioning import ProvisionIdentity

    email = f"google-{uuid4()}@example.test"
    password = "LocalGoogle123!"
    subject = uuid4().hex
    origin = "http://testserver"
    config = ManagementConfig(
        management_database_url,
        web_origin=origin,
        google_client_id="test-client",
        google_client_secret="test-secret",
    )
    identity = create_account_administration_services(config).provisioning.provision(
        ProvisionIdentity(
            None, "Ada", "Lovelace", email, "+12025550123", "US", None, password
        )
    )

    class Provider:
        calls = 0

        def authorization_url(self, *, state, nonce, verifier):
            assert nonce and verifier
            return "https://accounts.google.com/?" + urlencode({"state": state})

        def exchange(self, *, code, nonce, verifier):
            self.calls += 1
            assert code == "provider-code" and nonce and verifier
            return SimpleNamespace(subject=subject, email=self.google_email)

    provider = Provider()
    provider.google_email = email
    app = create_app(config, google_oauth=provider)

    def complete(client, location, *, state=None):
        challenge = parse_qs(urlsplit(location).query)["state"][0]
        return client.get(
            "/api/v1/auth/google/callback",
            params={"code": "provider-code", "state": state or challenge},
            follow_redirects=False,
        )

    with TestClient(app, base_url=origin) as client:
        assert client.post("/api/v1/auth/google/link").status_code == 401

        anonymous = client.get("/api/v1/auth/google/start", follow_redirects=False)
        assert (
            complete(client, anonymous.headers["location"], state="wrong").headers[
                "location"
            ]
            == "/login?google=failed"
        )
        assert provider.calls == 0
        anonymous = client.get("/api/v1/auth/google/start", follow_redirects=False)
        assert complete(client, anonymous.headers["location"]).headers["location"] == (
            "/login?google=failed"
        )
        assert client.get("/api/v1/sessions/current").status_code == 401

        login = client.post(
            "/api/v1/sessions", json={"email": email, "password": password}
        )
        assert login.status_code == 200
        assert client.post("/api/v1/auth/google/link").status_code == 403
        headers = {"X-CSRF-Token": login.json()["csrf_token"], "Origin": origin}
        pending = client.post("/api/v1/auth/google/link", headers=headers)
        login = client.post(
            "/api/v1/sessions", json={"email": email, "password": password}
        )
        assert login.status_code == 200
        assert (
            complete(client, pending.json()["authorization_url"]).headers["location"]
            == "/login?google=failed"
        )
        assert not client.get("/api/v1/auth/google").json()["linked"]
        headers["X-CSRF-Token"] = login.json()["csrf_token"]

        provider.google_email = "different@example.test"
        wrong_account = client.post("/api/v1/auth/google/link", headers=headers)
        assert (
            complete(client, wrong_account.json()["authorization_url"]).headers[
                "location"
            ]
            == "/profile?google=failed"
        )
        assert not client.get("/api/v1/auth/google").json()["linked"]

        provider.google_email = email
        link = client.post("/api/v1/auth/google/link", headers=headers)
        assert link.status_code == 200
        completed = complete(client, link.json()["authorization_url"])
        assert completed.headers["location"] == "/profile?google=linked"
        assert completed.headers["cache-control"] == "no-store"
        assert client.get("/api/v1/auth/google").json() == {
            "enabled": True,
            "linked": True,
        }

    with TestClient(app, base_url=origin) as client:
        start = client.get(
            "/api/v1/auth/google/start",
            params={"return": "/profile?tab=security"},
            follow_redirects=False,
        )
        completed = complete(client, start.headers["location"])
        assert completed.headers["location"] == "/profile?tab=security"
        current = client.get("/api/v1/sessions/current").json()
        assert current["account_id"] == str(identity.account_id)
        assert current["csrf_token"]

    with psycopg.connect(management_database_url) as conn:
        assert conn.execute(
            "SELECT google_subject FROM operational.accounts WHERE id = %s",
            (identity.account_id,),
        ).fetchone() == (subject,)
        conn.execute(
            "UPDATE operational.accounts SET status = 'disabled' WHERE id = %s",
            (identity.account_id,),
        )
    with TestClient(app, base_url=origin) as client:
        start = client.get("/api/v1/auth/google/start", follow_redirects=False)
        assert complete(client, start.headers["location"]).headers["location"] == (
            "/login?google=failed"
        )
        assert client.get("/api/v1/sessions/current").status_code == 401


def test_google_callback_access_log_omits_authorization_details():
    from logging import INFO, LogRecord

    from huginn.management.presentation.api.access_log import _GoogleCallbackFilter

    request = LogRecord(
        "uvicorn.access",
        INFO,
        "",
        0,
        '%s - "%s %s HTTP/%s" %d',
        ("127.0.0.1", "GET", "/api/v1/auth/google/callback?code=private", "1.1", 303),
        None,
    )
    assert _GoogleCallbackFilter().filter(request)
    assert "/api/v1/auth/google/callback HTTP/" in request.getMessage()
    assert "private" not in request.getMessage()
