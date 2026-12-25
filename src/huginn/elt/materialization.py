"""Reusable EU staging and downstream materialization stage wiring."""

from __future__ import annotations

from huginn.config import Config
from huginn.elt.gold.company import CompanyWriter
from huginn.elt.gold.company_signal import CompanySignalWriter
from huginn.elt.gold.repositories.company_repository import PostgresCompanyRepository
from huginn.elt.gold.repositories.company_signal_repository import (
    PostgresCompanySignalRepository,
)
from huginn.elt.silver.eu_startups_staging import EuStartupsStagingLoader
from huginn.elt.silver.manual_review import ManualReviewQueuer
from huginn.elt.silver.repositories.eu_startups_staging_repository import (
    PostgresEuStartupsStagingRepository,
)
from huginn.elt.silver.repositories.manual_review_repository import (
    PostgresManualReviewRepository,
)
from huginn.elt.silver.repositories.signal_resolution_repository import (
    PostgresSignalResolutionRepository,
)
from huginn.elt.silver.repositories.source_currentness_repository import (
    PostgresLifecycleRepository,
)
from huginn.elt.silver.services.source_currentness import run_reconcile
from huginn.elt.silver.signal_resolution import SignalResolver
from huginn.elt.silver.types.source_context import SourceName
from huginn.elt.stage_runner import Stage


def build_eu_startups_materialization_stages(
    config: Config,
    *,
    resolution_dependencies: tuple[str, ...] = ("silver.eu_startups_staging",),
    include_manual_review: bool = True,
    resolve_eu_startups_only: bool = False,
) -> list[Stage]:
    """Build EU staging and shared Silver/Gold materialization stages.

    Full-pipeline callers retain cross-source resolution by default. A caller
    that refreshes only EU staging can select the EU-only resolver so existing
    HN and YC resolved rows are not read or rewritten.
    """
    eu_startups_staging_loader = EuStartupsStagingLoader(
        PostgresEuStartupsStagingRepository(config.database_url)
    )
    signal_resolver = SignalResolver(
        PostgresSignalResolutionRepository(config.database_url)
    )
    # Set by staging, consumed by resolution, adr/0014 consequence 7. Stages
    # are built afresh for each run.
    eu_startups_staged = False

    def stage_eu_startups() -> int:
        nonlocal eu_startups_staged
        eu_startups_staged = False
        rows = eu_startups_staging_loader.load()
        eu_startups_staged = True
        return rows

    def resolve_shared() -> int:
        nonlocal eu_startups_staged
        include_eu_startups, eu_startups_staged = eu_startups_staged, False
        return signal_resolver.resolve_all(include_eu_startups=include_eu_startups)

    resolve = (
        signal_resolver.resolve_eu_startups
        if resolve_eu_startups_only
        else resolve_shared
    )
    company_writer = CompanyWriter(PostgresCompanyRepository(config.database_url))
    company_signal_writer = CompanySignalWriter(
        PostgresCompanySignalRepository(config.database_url)
    )

    def currentness_stage(source: SourceName) -> Stage:
        repository = PostgresLifecycleRepository(config.database_url)

        def reconcile() -> int:
            report = run_reconcile(source, repository)
            if report["status"] != "complete":
                raise RuntimeError(
                    f"source currentness reconciliation incomplete for {source}: "
                    f"{report.get('error_type', 'partial report')}"
                )
            return int(report["completed_count"])

        depends_on: tuple[str, ...] = ("gold.company_signal",)
        if source == "eu_startups":
            # Never reconcile EU-Startups over a failed staging, adr/0014.
            depends_on += ("silver.eu_startups_staging",)
        return Stage(
            name=f"silver.source_currentness.{source}",
            run=reconcile,
            depends_on=depends_on,
        )

    stages = [
        Stage(
            name="silver.eu_startups_staging",
            run=stage_eu_startups,
        ),
        Stage(
            name="silver.signal_resolution",
            run=resolve,
            depends_on=resolution_dependencies,
        ),
        Stage(
            name="gold.company",
            run=company_writer.write_all,
            run_managed=company_writer.write_all,
            depends_on=("silver.signal_resolution",),
        ),
        Stage(
            name="gold.company_signal",
            run=company_signal_writer.write_all,
            depends_on=("silver.signal_resolution", "gold.company"),
        ),
        currentness_stage("eu_startups" if resolve_eu_startups_only else "hn"),
    ]
    if not resolve_eu_startups_only:
        stages.append(currentness_stage("yc"))
        stages.append(currentness_stage("eu_startups"))
    if include_manual_review:
        manual_review_queuer = ManualReviewQueuer(
            PostgresManualReviewRepository(config.database_url)
        )
        stages.insert(
            2,
            Stage(
                name="silver.manual_review",
                run=manual_review_queuer.queue_unmatched,
                depends_on=("silver.signal_resolution",),
            ),
        )
    return stages
