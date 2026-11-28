# Public account lifecycle

Public signup requires email verification before sign-in. The account uses one
email for sign-in, password recovery and eligible weekly digests. The address
is unique across accounts, ignoring case and surrounding whitespace. Account
security can request a replacement email. The current address remains active
until the recipient confirms the replacement.

Signup offers a country dropdown and derives the phone calling prefix from
that choice. Enter the national number; spaces and hyphens are normalized.
Signup and reset passwords require 8–16 characters, a letter, a number and a
special character. Browser and server enforce the same rules. Existing longer
passwords remain usable for login.

## Deployment

1. Apply the account lifecycle migration before deploying lifecycle account writers:

   ```bash
   rtk proxy psql "$HUGINN_MANAGEMENT_DATABASE_URL" -v ON_ERROR_STOP=1 -f db/schema/operational-account-lifecycle.sql
   ```

   The migration preserves accounts, passwords and active/disabled state.
   It consolidates legacy addresses into `operational.users.email`, favoring
   a verified address or the address awaiting required signup verification.
   Trusted accounts keep their current contact address and verification state.
   If two accounts resolve to the same address, the entire transaction aborts.
   Existing proofs for the retained address stay valid until their usual expiry.
   Fresh databases receive the same schema from `operational.sql`.

2. Configure the management API and the separate mail worker with the same
   database, authenticated-encryption key and trusted web origin. Generate a
   Fernet key with the installed Python environment and store it in deployment
   secret configuration:

   ```bash
   rtk proxy .venv/bin/python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'
   ```

   Set `HUGINN_LIFECYCLE_PROOF_KEY` to that key and `HUGINN_WEB_ORIGIN` to the
   browser origin, such as `https://huginn.example`. An origin has no credentials,
   query or fragment and no path other than `/`. Staging and production require
   HTTPS. Keep the key stable while queued ciphertext remains; replacing it
   makes earlier queued payloads unreadable. Do not put it in source control,
   SQL, logs or command-line arguments.

3. Configure SMTP:

   | Environment variable | Default / accepted values |
   | --- | --- |
   | `HUGINN_SMTP_HOST` | `localhost` |
   | `HUGINN_SMTP_PORT` | `1025`, range 1–65535 |
   | `HUGINN_SMTP_TLS` | `none`, `starttls`, `implicit` |
   | `HUGINN_SMTP_SENDER` | `no-reply@huginn.local` |
   | `HUGINN_SMTP_USERNAME` / `HUGINN_SMTP_PASSWORD` | Optional paired credentials |

   Use a local SMTP sink with `none` for development. Use the transport settings
   required by your deployment mail server. The API can boot without lifecycle
   mail configuration; requests needing a new delivery intent return a sanitized
   503 until the key and origin are configured. The worker requires both.

4. Run the mail worker separately from the API:

   ```bash
   rtk proxy .venv/bin/python -m huginn.management.presentation.cli.lifecycle_mail_worker --once
   rtk proxy .venv/bin/python -m huginn.management.presentation.cli.lifecycle_mail_worker --poll-seconds 5
   ```

   `--once` claims at most one message. Poll seconds must be 1–60. SIGINT/SIGTERM
   stops new claims and lets the current bounded attempt finish. Normal startup
   never applies DDL. See [management foundation](management-foundation.md)
   for API startup and session configuration.

## Google sign-in

Create a Web application OAuth client in Google Cloud. Register the exact
callback URL, for example `https://huginn.live/api/v1/auth/google/callback`.
Apply `db/schema/operational-google-sign-in.sql` to existing databases, then
set `HUGINN_GOOGLE_CLIENT_ID`, `HUGINN_GOOGLE_CLIENT_SECRET`, and the existing
`HUGINN_WEB_ORIGIN` on the API service. With both Google values unset, password
sign-in works as usual and Google sign-in is hidden.

Users sign in with their Huginn password first and connect Google from Security.
Google must report a verified address that matches the Huginn account email.
Once connected, Google sign-in identifies the account by its Google subject and
issues a normal Huginn session. The Google callback can neither create a Huginn
account nor change its email. Huginn stores the subject and discards provider tokens.

## Delivery and recovery

Signup commits Account, User, empty Profile, verification state, proof
and encrypted delivery intent together. It issues no session. Duplicate signup,
resend and forgot-password receipts never claim that mail was sent or reveal
account eligibility. Verification and reset links use fragments; opening a
page does not consume a proof. Click Verify email or Save password explicitly.
The browser clears the fragment and keeps proof material only in page memory.
Reopening the original mail link is necessary after reload.

Existing trusted accounts retain sign-in after migration. In Account security,
they can verify their current email or request a replacement. Pending
replacements travel in the verification link and delivery uses the encrypted
outbox. The proof stores a fingerprint of the email. Owner provisioning creates
the verification state in the same transaction as the account. A missing
verification state is treated as an integrity error.

Reset changes the password, revokes every session and invalidates outstanding
reset proofs atomically. The browser clears its session and requires explicit
login with the new password. Disabled accounts remain disabled.

The outbox encrypts recipient and raw proof together. Workers claim using
`FOR UPDATE SKIP LOCKED`, commit a random owner token and 120-second lease,
then perform SMTP outside the identity transaction. Each claim increments the
five-attempt budget. The whole SMTP attempt has a 30-second bound; guarded
identity/ownership/settlement queries have five-second SQL bounds. Workers
check current proof, identity and live ownership before sending. Terminal
outcomes scrub ciphertext; logs contain safe message IDs and outcome codes.
Retry backoff starts at 60 seconds, doubles and caps at 15 minutes.

SMTP acceptance and SQL settlement cannot commit together. A crash or uncertain
send can deliver the same link again. Lease tokens fence stale settlement;
single-use proofs keep duplicate mail safe. A proof invalidated during SMTP
may arrive but remains unusable. Exhausted or invalid-payload messages are
terminal; a user can request a replacement under the normal limits.

| Policy variable | Default | Allowed maximum |
| --- | --- | --- |
| `HUGINN_VERIFICATION_TTL_SECONDS` | 86400 | 604800 |
| `HUGINN_RESET_TTL_SECONDS` | 1800 | 86400 |
| `HUGINN_RECEIPT_USERNAME_LIMIT` | 5 per hour | 1000 |
| `HUGINN_RECEIPT_EMAIL_LIMIT` | 5 per hour | 1000 |
| `HUGINN_RECEIPT_IP_LIMIT` | 20 per hour | 10000 |
| `HUGINN_PROOF_IP_LIMIT` | 10 per minute | 1000 |

All policy values must be positive integers. Signup reserves username and email
limits; resend and recovery reserve email limits. Persisted limits run before account
lookup. A separate 60-second delivery cooldown returns the same generic receipt.
Client identity uses the direct peer address, never arbitrary forwarded headers.

## Verification and rollback

Lifecycle tests use disposable PostgreSQL 16 from `tests.postgres_harness`.
Browser tests start the real API, a loopback SMTP sink and a test-only mailbox
viewer on port 8025. The viewer is part of the test fixture, not the production
API. It exposes test proofs and must remain loopback-only. The fixture generates
its own temporary encryption key and destroys its provisioned database on exit.

The current local preview also captures SMTP locally. Open
`http://127.0.0.1:8025/messages` to view its messages and open their links manually.
This server does not deliver to a real inbox and incurs no email-service charge.
The user explicitly deferred connecting a real SMTP service; provider credentials
and production delivery remain deployment configuration for later.

```bash
rtk proxy .venv/bin/python -m pytest -q
rtk proxy .venv/bin/python -m compileall -q src tests
rtk proxy .venv/bin/ruff check .
rtk proxy .venv/bin/ruff format --check .
rtk proxy npm --prefix frontend run check
rtk proxy npm --prefix frontend run test:e2e
rtk openspec validate public-account-lifecycle --strict
```

Use foundation's pinned Node 24/npm 12.2.0 and installed Playwright Chromium
for frontend commands. Browser tests require Docker and free loopback ports
8000, 4173 and 8025. See [web UI foundation](web-ui-foundation.md) for prerequisites.

Stop public lifecycle traffic and the mail worker before rolling back a
deployment. The single-email schema requires a compatible server and worker.
Keep the verification sign-in gate for public accounts when selecting a
rollback build.
