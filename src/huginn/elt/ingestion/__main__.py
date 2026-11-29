"""CLI entrypoint: `python -m huginn.elt.ingestion`. See architecture
document section 5 (ingestion) and section 10 (orchestration: cron plus
job_runs, no framework at this scale; Jira KAN-9 tracks any future upgrade).
"""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence

import requests

from huginn.config import Config, load_config
from huginn.elt.bronze.api_ingest_store import PostgresApiIngestStore
from huginn.elt.bronze.repositories.api_ingest_repository import (
    PostgresApiIngestRepository,
)
from huginn.elt.bronze.repositories.eu_startups_discovery_repository import (
    PostgresEuStartupsDiscoveryRepository,
)
from huginn.elt.bronze.repositories.eu_startups_enrichment_repository import (
    PostgresEuStartupsEnrichmentRepository,
)
from huginn.elt.gold.repositories.company_repository import PostgresCompanyRepository
from huginn.elt.ingestion.adapters.eu_startups import EuStartupsDiscoveryAdapter
from huginn.elt.ingestion.adapters.eu_startups_enrichment import (
    EuStartupsEnrichmentAdapter,
)
from huginn.elt.ingestion.adapters.hn import HackerNewsAdapter
from huginn.elt.ingestion.adapters.opencorporates import OpenCorporatesAdapter
from huginn.elt.ingestion.adapters.yc import YcDirectoryAdapter
from huginn.elt.ingestion.connectors.algolia import AlgoliaConnector
from huginn.elt.ingestion.connectors.firebase import FirebaseConnector
from huginn.elt.ingestion.connectors.yc_directory_credentials import (
    fetch_published_yc_key,
)
from huginn.elt.ingestion.connectors.yc_secret_store import SecretsManagerYcKeyStore
from huginn.elt.ingestion.constants.yc_directory import (
    YC_ALGOLIA_APP_ID,
    YC_ALGOLIA_INDEX,
)
from huginn.elt.ingestion.eu_startups_discovery_runner import (
    EuStartupsDiscoveryRunner,
)
from huginn.elt.ingestion.eu_startups_enrichment_runner import (
    EuStartupsEnrichmentRunner,
)
from huginn.elt.ingestion.service import IngestionService
from huginn.elt.ingestion.services.yc_key_preflight import resolve_yc_key
from huginn.elt.materialization import build_eu_startups_materialization_stages
from huginn.elt.stage_runner import Stage, run_stages
from huginn.ops.job_runs import JobRunStatus, JobRunWriterPort
from huginn.ops.postgres_job_run_writer import PostgresJobRunWriter

# OpenCorporates' free tier caps at 50 requests/day (docs/sources/
# opencorporates-api.md, Access); this is a simple per-run call budget, not
# the stateful cross-run quota tracker architecture-notes/
# opencorporates-fetch-plan.md section 7 explicitly defers.
OPENCORPORATES_MAX_CALLS = 50
EU_STARTUPS_DISCOVERY_COMMAND = "eu-startups-discovery"
EU_STARTUPS_ENRICHMENT_COMMAND = "eu-startups-enrichment"
EU_STARTUPS_ENRICHMENT_MAX_CALLS = 50

logger = logging.getLogger(__name__)


def _yc_algolia(key: str) -> AlgoliaConnector:
    return AlgoliaConnector(
        app_id=YC_ALGOLIA_APP_ID, index=YC_ALGOLIA_INDEX, api_key=key
    )


def _validate_yc_key(key: str) -> bool:
    try:
        count = _yc_algolia(key).total_hit_count()
    except requests.RequestException, ValueError, TypeError, KeyError:
        return False
    return type(count) is int and count > 0


def build_hn_yc_sources(config: Config) -> list[YcDirectoryAdapter | HackerNewsAdapter]:
    """Construct the HN and YC adapters, wired to their real connectors.

    Shared by `build_service` below and
    `huginn.elt.__main__._run_ingestion`, so the two entrypoints' HN/YC
    wiring cannot drift apart. Limited to these two sources on purpose:
    OpenCorporates needs a Gold read and its own token, which is why
    `huginn.elt.__main__`'s pipeline entrypoint does not include it (see
    that module's own docstring).
    """

    def load_algolia() -> AlgoliaConnector:
        if config.yc_algolia_secret_arn is None:
            return _yc_algolia(config.yc_algolia_api_key)
        key = resolve_yc_key(
            SecretsManagerYcKeyStore(config.yc_algolia_secret_arn),
            fetch_published_yc_key,
            _validate_yc_key,
        )
        return _yc_algolia(key)

    return [
        HackerNewsAdapter(firebase=FirebaseConnector()),
        YcDirectoryAdapter(load_algolia),
    ]


def build_service(config: Config) -> IngestionService:
    """Construct IngestionService with the real adapters and Postgres-backed
    ports. Separated from `main()` so the wiring is testable without a live
    database or network call (CLAUDE.md code standard 4).

    The `bronze.api_ingest` repository is built once here and injected, so
    every consumer of that table shares one implementation of its queries.
    `StatePort`/`PostgresApiIngestState` still has no caller (Jira KAN-46).

    This is also where the third-party API clients are constructed and handed
    to the adapters that use them, so the adapters never build their own
    transport and the whole service stays constructible without a network call.

    Unlike `HackerNewsAdapter`/`YcDirectoryAdapter`, `OpenCorporatesAdapter`
    is not stateless: it needs a Gold read to learn which company names this
    run should search for (architecture-notes/opencorporates-fetch-plan.md
    section 5). The adapter invokes this composition-root loader lazily from
    `fetch()`, keeping service construction free of database I/O without
    leaking the cross-layer read into `IngestionService`.
    """
    api_ingest_repository = PostgresApiIngestRepository(config.database_url)

    def load_opencorporates_companies() -> list[str]:
        """Load the bounded Gold candidate set described in the fetch plan.

        See architecture-notes/opencorporates-fetch-plan.md section 5.
        """
        with PostgresCompanyRepository(config.database_url) as company_repository:
            return company_repository.read_unenriched_company_names(
                OPENCORPORATES_MAX_CALLS
            )

    return IngestionService(
        sources=[
            *build_hn_yc_sources(config),
            OpenCorporatesAdapter(
                company_loader=load_opencorporates_companies,
                max_calls=OPENCORPORATES_MAX_CALLS,
            ),
        ],
        raw_store=PostgresApiIngestStore(
            api_ingest_repository,
            stable_fields_by_source={
                "opencorporates": OpenCorporatesAdapter.stable_fields
            },
        ),
        job_run_writer=PostgresJobRunWriter(config.database_url),
    )


def build_eu_startups_discovery_runner(
    config: Config,
    *,
    allow_initial_backfill: bool = False,
    job_run_writer: JobRunWriterPort | None = None,
) -> EuStartupsDiscoveryRunner:
    """Construct the source-specific transactional EU discovery pipeline."""
    return EuStartupsDiscoveryRunner(
        adapter=EuStartupsDiscoveryAdapter(),
        repository=PostgresEuStartupsDiscoveryRepository(config.database_url),
        job_run_writer=job_run_writer or PostgresJobRunWriter(config.database_url),
        allow_initial_backfill=allow_initial_backfill,
    )


def build_eu_startups_enrichment_runner(
    config: Config,
) -> EuStartupsEnrichmentRunner:
    """Construct the bounded, source-specific EU enrichment pipeline."""

    def load_eu_startups_candidates() -> list[str]:
        with PostgresCompanyRepository(config.database_url) as company_repository:
            return company_repository.read_company_names_pending_eu_startups_search(
                EU_STARTUPS_ENRICHMENT_MAX_CALLS
            )

    return EuStartupsEnrichmentRunner(
        adapter=EuStartupsEnrichmentAdapter(
            company_loader=load_eu_startups_candidates,
            max_calls=EU_STARTUPS_ENRICHMENT_MAX_CALLS,
        ),
        repository=PostgresEuStartupsEnrichmentRepository(config.database_url),
        job_run_writer=PostgresJobRunWriter(config.database_url),
    )


def build_eu_startups_enrichment_stages(config: Config) -> list[Stage]:
    """Build only EU staging and the shared resolution/Gold materializers."""
    return build_eu_startups_materialization_stages(
        config,
        include_manual_review=False,
        resolve_eu_startups_only=True,
    )


def main(argv: Sequence[str] = ()) -> None:
    """Run the selected ingestion path. The application entrypoint, not library
    code, so it owns logging configuration (adr/0005-logging-required-from-day-one.md).

    With no command, preserve the shared HN/YC/OpenCorporates ingestion pass.
    The explicit EU-Startups commands invoke their dedicated transactional
    runners instead of changing ``IngestionService``.

    Exits non-zero if any source failed: `run_once()` isolates per-source
    failures internally (so cron gets one clean process per scheduled run
    regardless of which sources fail), but the exit code is the only signal
    cron-based alerting can act on, so it must not stay 0 when a source
    genuinely failed.

    A missing required variable is logged and exits 1 the same way. It
    cannot reach `job_runs`, since no service is built when config loading
    fails, so the log record is the whole of the available signal. The
    handler is narrow on purpose: `config.py` raises `RuntimeError` for a
    missing variable, and anything else it raises is a defect that should
    keep propagating rather than exit as a clean non-zero.
    """
    parser = argparse.ArgumentParser(description="Run Huginn ingestion")
    parser.add_argument(
        "command",
        nargs="?",
        choices=(EU_STARTUPS_DISCOVERY_COMMAND, EU_STARTUPS_ENRICHMENT_COMMAND),
        help="optional source-specific ingestion command",
    )
    parser.add_argument(
        "--allow-initial-backfill",
        action="store_true",
        help="authorize the initial EU-Startups historical discovery crawl",
    )
    args = parser.parse_args(argv)
    if args.allow_initial_backfill and args.command != EU_STARTUPS_DISCOVERY_COMMAND:
        parser.error("--allow-initial-backfill requires eu-startups-discovery")
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s"
    )
    try:
        config = load_config()
    except RuntimeError as error:
        logger.error("%s", error)
        sys.exit(1)
    if args.command == EU_STARTUPS_DISCOVERY_COMMAND:
        build_eu_startups_discovery_runner(
            config, allow_initial_backfill=args.allow_initial_backfill
        ).run()
        return
    if args.command == EU_STARTUPS_ENRICHMENT_COMMAND:
        build_eu_startups_enrichment_runner(config).run()
        statuses = run_stages(
            build_eu_startups_enrichment_stages(config),
            PostgresJobRunWriter(config.database_url),
        )
        if any(status != JobRunStatus.SUCCEEDED for status in statuses.values()):
            sys.exit(1)
        return

    failed_count = build_service(config).run_once()
    if failed_count:
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
