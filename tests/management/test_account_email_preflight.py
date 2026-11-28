import json
from uuid import uuid4

import psycopg

from huginn.management.account_email_preflight import main
from tests.postgres_harness import provisioned_postgres


def _account(connection, *, email=None, verified=False, required=False, identity=True):
    account_id = uuid4()
    connection.execute(
        "INSERT INTO operational.accounts (id, username, password_hash) "
        "VALUES (%s, %s, 'retained-hash')",
        (account_id, str(account_id)),
    )
    if email is not None:
        connection.execute(
            "INSERT INTO operational.users "
            "(account_id, first_name, last_name, email, phone_number, country_of_residence) "
            "VALUES (%s, 'Test', 'Owner', %s, '+12025550100', 'US')",
            (account_id, email),
        )
    if identity:
        connection.execute(
            "INSERT INTO operational.account_recovery_identity "
            "(account_id, verification_required, verified_at) "
            "VALUES (%s, %s, CASE WHEN %s THEN now() ELSE NULL END)",
            (account_id, required, verified),
        )
    return str(account_id)


def _snapshot(connection):
    return connection.execute(
        "SELECT to_jsonb(a), to_jsonb(u), to_jsonb(r) "
        "FROM operational.accounts a "
        "LEFT JOIN operational.users u ON u.account_id = a.id "
        "LEFT JOIN operational.account_recovery_identity r ON r.account_id = a.id "
        "ORDER BY a.id"
    ).fetchall()


def test_cutover_preflight_flags_legacy_conflicts_without_disclosing_or_editing_addresses(
    capsys,
):
    with (
        provisioned_postgres("huginn_email_preflight") as database_url,
        psycopg.connect(database_url, autocommit=True) as connection,
    ):
        _account(connection, email="clean@example.test", verified=True)
        assert main([], database_url=database_url) == 0
        assert json.loads(capsys.readouterr().out) == {
            "accounts_checked": 1,
            "blocked_accounts": 0,
            "findings": [],
        }

        # Simulate an older deployment without normalized uniqueness.
        connection.execute("DROP INDEX operational.users_email_lower_key")
        verified = _account(connection, email="shared@example.test", verified=True)
        owner = _account(connection, email="Shared@example.test")
        _account(connection, email="unverified@example.test", required=True)
        founder = _account(connection, email="craig@huginn.local")
        malformed = _account(connection, email="bad-address")
        userless = _account(connection)
        no_identity = _account(
            connection, email="no-identity@example.test", identity=False
        )
        before = _snapshot(connection)

        assert main([], database_url=database_url) == 2
        output = capsys.readouterr().out
        assert "@" not in output
        report = json.loads(output)
        findings = {row["account_id"]: set(row["issues"]) for row in report["findings"]}
        assert report["accounts_checked"] == 8
        assert report["blocked_accounts"] == 6
        assert findings == {
            verified: {"duplicate_candidate"},
            owner: {"duplicate_candidate"},
            founder: {"founder_placeholder"},
            malformed: {"missing_or_invalid_sign_in_email"},
            userless: {"missing_user", "missing_or_invalid_sign_in_email"},
            no_identity: {"missing_recovery_identity"},
        }

        assert main(["--include-addresses"], database_url=database_url) == 2
        report = json.loads(capsys.readouterr().out)
        rows = {row["account_id"]: row for row in report["findings"]}
        assert rows[verified]["email"] == "shared@example.test"
        assert rows[owner]["email"] == "Shared@example.test"
        assert _snapshot(connection) == before
