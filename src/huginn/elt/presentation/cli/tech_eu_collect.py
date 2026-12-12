"""Operator-only Tech.eu collection command."""

from __future__ import annotations

import argparse
import logging
import os
import time
from datetime import UTC, date, datetime, timedelta


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect Tech.eu records into Bronze")
    parser.add_argument("--seed-days", type=int, default=30)
    parser.add_argument("--seed-from", type=date.fromisoformat)
    parser.add_argument("--seed-to", type=date.fromisoformat)
    parser.add_argument("--max-profile-requests", type=int, default=100)
    parser.add_argument("--request-budget", type=int, default=500)
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s"
    )
    database_url = os.environ.get("HUGINN_DATABASE_URL")
    if not database_url:
        parser.error("HUGINN_DATABASE_URL is required")
    to_date = args.seed_to or datetime.now(UTC).date()
    from_date = args.seed_from or (to_date - timedelta(days=max(1, args.seed_days) - 1))
    from requests import Session

    from huginn.elt.bronze.repositories.tech_eu_page_repository import (
        PostgresTechEuPageRepository,
    )
    from huginn.elt.ingestion.connectors.tech_eu import TechEuConnector
    from huginn.elt.ingestion.services.tech_eu_collector import TechEuCollector

    connector = TechEuConnector(Session(), deadline=time.monotonic() + 900)
    collector = TechEuCollector(
        connector,
        PostgresTechEuPageRepository(database_url),
        request_budget=args.request_budget,
        max_profile_requests=args.max_profile_requests,
    )
    collector.run(from_date=from_date, to_date=to_date)
    if collector.incomplete:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
