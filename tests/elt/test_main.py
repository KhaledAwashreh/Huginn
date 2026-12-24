from __future__ import annotations

from dataclasses import replace

import pytest

from huginn.config import Config
from huginn.elt import materialization
from huginn.elt.__main__ import build_stages
from huginn.ops.job_runs import JobRun
from huginn.pipeline_control.infrastructure import elt_pipeline_executor


def test_build_stages_wires_eu_startups_from_ingestion_through_resolution():
    stages = build_stages(
        Config(
            database_url="postgresql://example.invalid/huginn",
            yc_algolia_api_key="test-key",
        )
    )
    by_name = {stage.name: stage for stage in stages}

    assert "ingestion.eu_startups" in by_name
    discovery_runner = by_name["ingestion.eu_startups"].run.__self__
    assert discovery_runner._allow_initial_backfill is False
    assert by_name["silver.eu_startups_staging"].depends_on == (
        "ingestion.eu_startups",
    )
    assert by_name["silver.signal_resolution"].depends_on == (
        "silver.hn_staging",
        "silver.yc_staging",
    )
    assert by_name["gold.company"].depends_on == ("silver.signal_resolution",)
    assert by_name["gold.company_signal"].depends_on == (
        "silver.signal_resolution",
        "gold.company",
    )


def _run_full_graph(monkeypatch, *, failing: str | None):
    """Run the real stage graph with every stage body replaced."""
    config = Config(
        database_url="postgresql://example.invalid/huginn",
        yc_algolia_api_key="test-key",
    )
    ran: list[str] = []
    job_runs: list[JobRun] = []

    def body(name: str):
        def run() -> int:
            ran.append(name)
            if name == failing:
                raise RuntimeError(f"{name} failed")
            return 0

        return run

    stages = [
        replace(stage, run=body(stage.name), run_managed=None)
        for stage in build_stages(config)
    ]

    class FakeJobRunWriter:
        def write(self, job_run: JobRun) -> None:
            job_runs.append(job_run)

    monkeypatch.setattr(elt_pipeline_executor, "build_stages", lambda _: stages)
    monkeypatch.setattr(
        elt_pipeline_executor, "PostgresJobRunWriter", lambda _: FakeJobRunWriter()
    )
    exit_status = elt_pipeline_executor.EltPipelineExecutor(config).run(None)
    return exit_status, ran, {run.source: run.status for run in job_runs}


@pytest.mark.parametrize(
    "failing", ["ingestion.eu_startups", "silver.eu_startups_staging"]
)
def test_eu_startups_failure_does_not_block_hn_and_yc(monkeypatch, failing):
    exit_status, ran, statuses = _run_full_graph(monkeypatch, failing=failing)

    for name in (
        "silver.signal_resolution",
        "silver.manual_review",
        "gold.company",
        "gold.company_signal",
        "silver.source_currentness.hn",
        "silver.source_currentness.yc",
    ):
        assert statuses[name] == "succeeded", name
    assert statuses[failing] == "failed"
    assert statuses["silver.source_currentness.eu_startups"] == "skipped"
    assert "silver.source_currentness.eu_startups" not in ran
    assert exit_status == 1


def test_eu_startups_is_staged_before_resolution_when_it_succeeds(monkeypatch):
    exit_status, ran, statuses = _run_full_graph(monkeypatch, failing=None)

    assert ran.index("silver.eu_startups_staging") < ran.index(
        "silver.signal_resolution"
    )
    assert set(statuses.values()) == {"succeeded"}
    assert exit_status == 0


@pytest.mark.parametrize("outcome", ["succeeded", "failed", "skipped"])
def test_resolution_reads_eu_startups_only_after_staging_succeeded(
    monkeypatch, outcome
):
    reads: list[str] = []

    class FakeResolutionRepository:
        def __init__(self, _database_url: str) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_exc_info) -> None:
            pass

        def read_hn_postings(self) -> list:
            reads.append("hn")
            return []

        def read_yc_listings(self) -> list:
            reads.append("yc")
            return []

        def read_eu_startups_listings(self) -> list:
            reads.append("eu_startups")
            return []

        def read_domain_normalized_identities(self, _keys) -> list:
            return []

    def load(_loader) -> int:
        if outcome == "failed":
            raise RuntimeError("EU-Startups staging failed")
        return 0

    monkeypatch.setattr(
        materialization, "PostgresSignalResolutionRepository", FakeResolutionRepository
    )
    monkeypatch.setattr(materialization.EuStartupsStagingLoader, "load", load)
    by_name = {
        stage.name: stage
        for stage in build_stages(
            Config(
                database_url="postgresql://example.invalid/huginn",
                yc_algolia_api_key="test-key",
            )
        )
    }

    if outcome != "skipped":
        try:
            by_name["silver.eu_startups_staging"].run()
        except RuntimeError:
            assert outcome == "failed"
    by_name["silver.signal_resolution"].run()

    expected = ["hn", "yc"]
    if outcome == "succeeded":
        expected.append("eu_startups")
    assert reads == expected

    # The success is consumed: it never carries over to a later resolution.
    reads.clear()
    by_name["silver.signal_resolution"].run()
    assert reads == ["hn", "yc"]
