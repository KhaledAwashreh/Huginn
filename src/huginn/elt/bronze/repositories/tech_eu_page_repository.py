"""Atomic API Bronze page and Tech.eu checkpoint persistence."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Any

import psycopg

from huginn.elt.bronze.repositories.api_ingest_repository import (
    build_lookup_query,
    build_touch_query,
    build_write_query,
)
from huginn.elt.bronze.watermark import compute_exact_payload_hash


class PostgresTechEuPageRepository:
    def __init__(self, database_url: str) -> None:
        self.database_url = database_url

    def prepare_seed(
        self, from_date: date, to_date: date
    ) -> tuple[int, str | None, bool, date, date]:
        with psycopg.connect(self.database_url) as conn, conn.cursor() as cur:
            cur.execute(
                """INSERT INTO ops.tech_eu_checkpoint(walk,seed_from_date,seed_to_date)
                VALUES ('rounds_seed',%s,%s) ON CONFLICT(walk) DO NOTHING""",
                (from_date, to_date),
            )
            cur.execute(
                "SELECT version,next_cursor,seed_completed_at,seed_from_date,seed_to_date FROM ops.tech_eu_checkpoint WHERE walk='rounds_seed' FOR UPDATE"
            )
            version, cursor, completed, stored_from, stored_to = cur.fetchone()
            return version, cursor, completed is not None, stored_from, stored_to

    def profile_candidates(self, limit: int) -> tuple[str, ...]:
        with psycopg.connect(self.database_url) as conn, conn.cursor() as cur:
            cur.execute(
                """WITH candidates AS (
                    SELECT payload->'company'->>'id' AS company_id,
                           (NULLIF(btrim(payload->'company'->>'website'),'') IS NULL OR NULLIF(btrim(payload->'company'->>'description'),'') IS NULL) AS missing_context,
                           'round' AS candidate_kind
                    FROM bronze.api_ingest
                    WHERE source='tech_eu' AND (starts_with(stable_id,'round/') OR starts_with(stable_id,'round-detail/'))
                      AND payload->'company'->>'id' IS NOT NULL
                      AND payload->>'date' ~ '^\\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\\d|3[01])'
                      AND left(payload->>'date',10) BETWEEN ((now() AT TIME ZONE 'UTC')::date - 29)::text
                          AND (now() AT TIME ZONE 'UTC')::date::text
                      AND NOT EXISTS (
                          SELECT 1 FROM bronze.api_ingest withdrawn
                          WHERE withdrawn.source='tech_eu'
                            AND withdrawn.stable_id='round-withdrawal/' || split_part(bronze.api_ingest.stable_id,'/',2))
                    UNION ALL
                    SELECT split_part(stable_id,'/',2),
                           (NULLIF(btrim(payload->>'website'),'') IS NULL OR NULLIF(btrim(payload->>'description'),'') IS NULL),
                           'summary' AS candidate_kind
                    FROM bronze.api_ingest
                    WHERE source='tech_eu' AND starts_with(stable_id,'company-summary/')
                      AND (NULLIF(btrim(payload->>'website'),'') IS NULL OR NULLIF(btrim(payload->>'description'),'') IS NULL)
                    UNION ALL
                    SELECT split_part(stable_id,'/',2), TRUE, 'stale_profile' AS candidate_kind
                    FROM bronze.api_ingest
                    WHERE source='tech_eu' AND starts_with(stable_id,'company-profile/')
                      AND last_checked_at <= now() - interval '6 hours'
                ), ranked AS (
                    SELECT DISTINCT ON (company_id) company_id, missing_context
                FROM candidates WHERE company_id IS NOT NULL
                  AND (candidate_kind='stale_profile' OR NOT EXISTS (SELECT 1 FROM bronze.api_ingest summary
                    WHERE summary.source='tech_eu'
                      AND summary.stable_id='company-summary/' || candidates.company_id
                      AND NULLIF(btrim(summary.payload->>'website'),'') IS NOT NULL
                      AND NULLIF(btrim(summary.payload->>'description'),'') IS NOT NULL))
                    ORDER BY company_id, missing_context DESC
                )
                SELECT ranked.company_id FROM ranked
                WHERE NOT EXISTS (SELECT 1 FROM bronze.api_ingest tombstone
                    WHERE tombstone.source='tech_eu' AND tombstone.stable_id='company-withdrawal/' || ranked.company_id)
                  AND NOT EXISTS (SELECT 1 FROM bronze.api_ingest profile
                    WHERE profile.source='tech_eu' AND profile.stable_id='company-profile/' || ranked.company_id
                      AND profile.last_checked_at > now() - interval '6 hours')
                ORDER BY missing_context DESC, md5(ranked.company_id || (now() AT TIME ZONE 'UTC')::date::text)
                LIMIT %s""",
                (limit,),
            )
            return tuple(row[0] for row in cur.fetchall())

    def commit_profile(
        self, *, company_id: str, payload: dict[str, Any], run_id: str
    ) -> int:
        stable_id = f"company-profile/{company_id}"
        digest = compute_exact_payload_hash(payload)
        with psycopg.connect(self.database_url) as conn, conn.cursor() as cur:
            cur.execute(*build_lookup_query("tech_eu", stable_id))
            prior = cur.fetchone()
            if prior is None or prior[0] != digest:
                cur.execute(
                    *build_write_query("tech_eu", stable_id, payload, digest, run_id)
                )
                return 1
            cur.execute(*build_touch_query("tech_eu", stable_id))
            return 0

    def has_withdrawal_gap(self) -> bool:
        with psycopg.connect(self.database_url) as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT EXISTS (SELECT 1 FROM ops.tech_eu_checkpoint WHERE withdrawal_gap_since IS NOT NULL)"
            )
            return bool(cur.fetchone()[0])

    def prepare_changes(self, walk: str) -> tuple[int, datetime, str | None]:
        with psycopg.connect(self.database_url) as conn, conn.cursor() as cur:
            cur.execute(
                "INSERT INTO ops.tech_eu_checkpoint(walk) VALUES (%s) ON CONFLICT(walk) DO NOTHING",
                (walk,),
            )
            cur.execute(
                "SELECT version,walk_since,walk_started_at,next_cursor,completed_through FROM ops.tech_eu_checkpoint WHERE walk=%s FOR UPDATE",
                (walk,),
            )
            version, since, started, cursor, completed = cur.fetchone()
            if since is None:
                if completed is None:
                    cur.execute(
                        "SELECT seed_from_date FROM ops.tech_eu_checkpoint WHERE walk='rounds_seed'"
                    )
                    row = cur.fetchone()
                    if row is None or row[0] is None:
                        raise RuntimeError("Tech.eu seed checkpoint is not initialized")
                    since = datetime.combine(row[0], datetime.min.time(), tzinfo=UTC)
                else:
                    since = completed - timedelta(minutes=15)
                started = datetime.now(UTC)
                cur.execute(
                    "UPDATE ops.tech_eu_checkpoint SET walk_since=%s,walk_started_at=%s,updated_at=now() WHERE walk=%s",
                    (since, started, walk),
                )
            return version, since, cursor

    def commit_page(
        self,
        *,
        walk: str,
        expected_version: int,
        records: Sequence[tuple[str, dict[str, Any]]],
        withdrawals: Sequence[tuple[str, dict[str, Any]]],
        next_cursor: str | None,
        run_id: str,
        terminal: bool,
        walk_started_at: datetime | None = None,
        withdrawal_gap_since: datetime | None = None,
    ) -> int:
        written = 0
        with psycopg.connect(self.database_url) as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT version,walk_started_at FROM ops.tech_eu_checkpoint WHERE walk=%s FOR UPDATE",
                (walk,),
            )
            state = cur.fetchone()
            if state is None or state[0] != expected_version:
                raise RuntimeError(
                    f"stale Tech.eu checkpoint {walk!r}: expected {expected_version}, found {None if state is None else state[0]}"
                )
            for stable_id, payload in (*records, *withdrawals):
                digest = compute_exact_payload_hash(payload)
                cur.execute(*build_lookup_query("tech_eu", stable_id))
                prior = cur.fetchone()
                if prior is None or prior[0] != digest:
                    cur.execute(
                        *build_write_query(
                            "tech_eu", stable_id, payload, digest, run_id
                        )
                    )
                    written += 1
                else:
                    cur.execute(*build_touch_query("tech_eu", stable_id))
            if terminal and walk == "rounds_seed":
                cur.execute(
                    "UPDATE ops.tech_eu_checkpoint SET version=version+1,updated_at=now(),next_cursor=NULL,seed_completed_at=now() WHERE walk=%s AND version=%s",
                    (walk, expected_version),
                )
            elif terminal and walk != "rounds_seed":
                started = state[1] or walk_started_at
                cur.execute(
                    """UPDATE ops.tech_eu_checkpoint SET version=version+1,updated_at=now(),next_cursor=NULL,
                    completed_through=%s,walk_since=NULL,walk_started_at=NULL,
                    withdrawal_gap_since=LEAST(withdrawal_gap_since,%s::timestamptz)
                    WHERE walk=%s AND version=%s""",
                    (
                        started,
                        withdrawal_gap_since,
                        walk,
                        expected_version,
                    ),
                )
            else:
                cur.execute(
                    """UPDATE ops.tech_eu_checkpoint SET version=version+1,updated_at=now(),next_cursor=%s,
                    withdrawal_gap_since=LEAST(withdrawal_gap_since,%s::timestamptz)
                    WHERE walk=%s AND version=%s""",
                    (
                        next_cursor,
                        withdrawal_gap_since,
                        walk,
                        expected_version,
                    ),
                )
            if cur.rowcount != 1:
                raise RuntimeError(f"Tech.eu checkpoint changed during commit: {walk}")
        return written
