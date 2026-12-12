from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from pathlib import Path
from threading import Barrier

import psycopg
import pytest
from psycopg.types.json import Jsonb

from huginn.elt.bronze.repositories.tech_eu_page_repository import (
    PostgresTechEuPageRepository,
)

SCHEMA = Path(__file__).resolve().parents[3] / "db" / "schema"


def test_page_and_checkpoint_commit_atomically_and_replay(
    integration_database_url: str,
):
    with psycopg.connect(integration_database_url) as conn:
        conn.execute((SCHEMA / "ops-tech-eu-checkpoint.sql").read_text())
    repository = PostgresTechEuPageRepository(integration_database_url)
    walk = "rounds_seed"
    record_id = f"round-detail/test-{uuid.uuid4()}"
    with psycopg.connect(integration_database_url) as conn:
        conn.execute("DELETE FROM ops.tech_eu_checkpoint WHERE walk=%s", (walk,))
    repository.prepare_seed(date(2026, 11, 1), date(2026, 11, 30))
    version, _, _, _, _ = repository.prepare_seed(date(2026, 11, 1), date(2026, 11, 30))
    record = {"id": record_id, "date": "2021-01-01"}
    written = repository.commit_page(
        walk=walk,
        expected_version=version,
        records=((record_id, record),),
        withdrawals=(),
        next_cursor=None,
        run_id=str(uuid.uuid4()),
        terminal=True,
    )
    assert written == 1
    with psycopg.connect(integration_database_url) as conn:
        payload, checkpoint = conn.execute(
            "SELECT payload,(SELECT seed_completed_at FROM ops.tech_eu_checkpoint WHERE walk=%s) "
            "FROM bronze.api_ingest WHERE source='tech_eu' AND stable_id=%s",
            (walk, record_id),
        ).fetchone()
    assert payload == record
    assert checkpoint is not None
    version, _, complete, _, _ = repository.prepare_seed(
        date(2026, 11, 1), date(2026, 11, 30)
    )
    assert complete
    assert version == 1


def test_stale_checkpoint_rejects_page_without_bronze_write(
    integration_database_url: str,
):
    repository = PostgresTechEuPageRepository(integration_database_url)
    walk = "companies_changes"
    with psycopg.connect(integration_database_url) as conn:
        conn.execute("DELETE FROM ops.tech_eu_checkpoint WHERE walk=%s", (walk,))
        conn.execute("INSERT INTO ops.tech_eu_checkpoint(walk) VALUES (%s)", (walk,))
    version, _, _ = repository.prepare_changes(walk)
    record_id = f"company-summary/stale-{uuid.uuid4()}"
    repository.commit_page(
        walk=walk,
        expected_version=version,
        records=(),
        withdrawals=(),
        next_cursor="cursor-a",
        run_id=str(uuid.uuid4()),
        terminal=False,
        walk_started_at=datetime.now(UTC),
    )
    with pytest.raises(RuntimeError, match="stale Tech.eu checkpoint"):
        repository.commit_page(
            walk=walk,
            expected_version=version,
            records=((record_id, {"id": "stale"}),),
            withdrawals=(),
            next_cursor=None,
            run_id=str(uuid.uuid4()),
            terminal=True,
        )
    with psycopg.connect(integration_database_url) as conn:
        count = conn.execute(
            "SELECT count(*) FROM bronze.api_ingest WHERE source='tech_eu' AND stable_id=%s",
            (record_id,),
        ).fetchone()[0]
    assert count == 0


def test_invalid_later_record_rolls_back_page_and_checkpoint(
    integration_database_url: str,
):
    repository = PostgresTechEuPageRepository(integration_database_url)
    walk = "companies_changes"
    with psycopg.connect(integration_database_url) as conn:
        conn.execute("DELETE FROM ops.tech_eu_checkpoint WHERE walk=%s", (walk,))
        conn.execute("INSERT INTO ops.tech_eu_checkpoint(walk) VALUES (%s)", (walk,))
    version, _, _ = repository.prepare_changes(walk)
    first_id = f"company-summary/rollback-{uuid.uuid4()}"
    second_id = f"company-summary/invalid-{uuid.uuid4()}"
    with pytest.raises(psycopg.Error):
        repository.commit_page(
            walk=walk,
            expected_version=version,
            records=((first_id, {"id": first_id}), (second_id, {"value": "\x00"})),
            withdrawals=(),
            next_cursor="cursor-that-must-not-advance",
            run_id=str(uuid.uuid4()),
            terminal=False,
        )
    with psycopg.connect(integration_database_url) as conn:
        count = conn.execute(
            "SELECT count(*) FROM bronze.api_ingest WHERE source='tech_eu' AND stable_id = ANY(%s)",
            ([first_id, second_id],),
        ).fetchone()[0]
        state = conn.execute(
            "SELECT version,next_cursor FROM ops.tech_eu_checkpoint WHERE walk=%s",
            (walk,),
        ).fetchone()
    assert count == 0
    assert state == (version, None)


def test_competing_page_commits_only_accept_one_checkpoint_version(
    integration_database_url: str,
):
    repository = PostgresTechEuPageRepository(integration_database_url)
    walk = "rounds_changes"
    with psycopg.connect(integration_database_url) as conn:
        conn.execute("DELETE FROM ops.tech_eu_checkpoint WHERE walk=%s", (walk,))
        conn.execute("INSERT INTO ops.tech_eu_checkpoint(walk) VALUES (%s)", (walk,))
    version, _, _ = repository.prepare_changes(walk)
    ids = [f"round/race-{uuid.uuid4()}" for _ in range(2)]
    barrier = Barrier(2)

    def commit(record_id: str) -> str:
        barrier.wait()
        try:
            repository.commit_page(
                walk=walk,
                expected_version=version,
                records=((record_id, {"id": record_id}),),
                withdrawals=(),
                next_cursor=f"cursor-{record_id}",
                run_id=str(uuid.uuid4()),
                terminal=False,
            )
            return "committed"
        except RuntimeError as error:
            assert "stale Tech.eu checkpoint" in str(error)
            return "stale"

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = tuple(executor.map(commit, ids))
    assert sorted(outcomes) == ["committed", "stale"]
    with psycopg.connect(integration_database_url) as conn:
        stored = conn.execute(
            "SELECT stable_id FROM bronze.api_ingest WHERE source='tech_eu' AND stable_id=ANY(%s)",
            (ids,),
        ).fetchall()
        state = conn.execute(
            "SELECT version,next_cursor FROM ops.tech_eu_checkpoint WHERE walk=%s",
            (walk,),
        ).fetchone()
    assert len(stored) == 1
    assert state[0] == version + 1
    assert state[1] is not None


def test_repeated_withdrawal_is_idempotent(integration_database_url: str):
    repository = PostgresTechEuPageRepository(integration_database_url)
    walk = "rounds_changes"
    with psycopg.connect(integration_database_url) as conn:
        conn.execute("DELETE FROM ops.tech_eu_checkpoint WHERE walk=%s", (walk,))
        conn.execute("INSERT INTO ops.tech_eu_checkpoint(walk) VALUES (%s)", (walk,))
    version, since, _ = repository.prepare_changes(walk)
    with psycopg.connect(integration_database_url) as conn:
        walk_started_at = conn.execute(
            "SELECT walk_started_at FROM ops.tech_eu_checkpoint WHERE walk=%s", (walk,)
        ).fetchone()[0]
    stable_id = f"round-withdrawal/repeat-{uuid.uuid4()}"
    withdrawal = {"id": stable_id.rsplit("/", 1)[-1], "removedAt": None}
    first_written = repository.commit_page(
        walk=walk,
        expected_version=version,
        records=(),
        withdrawals=((stable_id, withdrawal),),
        next_cursor="cursor-next",
        run_id=str(uuid.uuid4()),
        terminal=False,
        withdrawal_gap_since=since,
    )
    second_written = repository.commit_page(
        walk=walk,
        expected_version=version + 1,
        records=(),
        withdrawals=((stable_id, withdrawal),),
        next_cursor=None,
        run_id=str(uuid.uuid4()),
        terminal=True,
    )
    with psycopg.connect(integration_database_url) as conn:
        count = conn.execute(
            "SELECT count(*) FROM bronze.api_ingest WHERE source='tech_eu' AND stable_id=%s",
            (stable_id,),
        ).fetchone()[0]
        checkpoint = conn.execute(
            "SELECT completed_through,withdrawal_gap_since,next_cursor FROM ops.tech_eu_checkpoint WHERE walk=%s",
            (walk,),
        ).fetchone()
    assert count == 1
    assert (first_written, second_written) == (1, 0)
    assert checkpoint == (walk_started_at, since, None)


def test_profile_candidates_include_only_incomplete_or_stale_identity_context(
    integration_database_url: str,
):
    repository = PostgresTechEuPageRepository(integration_database_url)
    fresh_profile_id = str(uuid.uuid4())
    stale_profile_id = str(uuid.uuid4())
    complete_summary_id = str(uuid.uuid4())
    run_id = uuid.uuid4()
    complete = {"website": "https://controlled.example", "description": "Company"}
    rows = (
        (f"company-summary/{fresh_profile_id}", complete),
        (f"company-summary/{stale_profile_id}", complete),
        (f"company-profile/{fresh_profile_id}", {"id": fresh_profile_id}),
        (f"company-profile/{stale_profile_id}", {"id": stale_profile_id}),
        (f"company-summary/{complete_summary_id}", complete),
    )
    with psycopg.connect(integration_database_url) as conn:
        for stable_id, payload in rows:
            conn.execute(
                """INSERT INTO bronze.api_ingest(source,stable_id,payload,content_hash,run_id)
                VALUES ('tech_eu',%s,%s,%s,%s) ON CONFLICT(source,stable_id) DO UPDATE
                SET payload=EXCLUDED.payload,content_hash=EXCLUDED.content_hash,run_id=EXCLUDED.run_id,
                    fetched_at=now(),last_checked_at=now()""",
                (stable_id, Jsonb(payload), uuid.uuid4().hex, run_id),
            )
        conn.execute(
            "UPDATE bronze.api_ingest SET last_checked_at=now()-interval '7 hours' WHERE source='tech_eu' AND stable_id=%s",
            (f"company-profile/{stale_profile_id}",),
        )

    candidates = set(repository.profile_candidates(10_000))

    assert stale_profile_id in candidates
    assert fresh_profile_id not in candidates
    assert complete_summary_id not in candidates
