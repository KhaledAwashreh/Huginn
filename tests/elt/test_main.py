from __future__ import annotations

from dataclasses import replace

import pytest

from huginn.config import Config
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
