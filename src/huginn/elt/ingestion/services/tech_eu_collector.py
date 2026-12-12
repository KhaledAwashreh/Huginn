"""Orchestrates isolated Tech.eu collection walks."""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, date, datetime

from huginn.elt.bronze.models.tech_eu_page import TechEuPage
from huginn.elt.bronze.repositories.protocols.tech_eu_checkpoint import (
    TechEuCheckpointPort,
)
from huginn.elt.ingestion.ports import TechEuSourcePort
from huginn.elt.ingestion.tech_eu_errors import BudgetExhausted, TechEuError

logger = logging.getLogger(__name__)


class TechEuCollector:
    def __init__(
        self,
        connector: TechEuSourcePort,
        repository: TechEuCheckpointPort,
        *,
        request_budget: int = 500,
        max_profile_requests: int = 100,
    ) -> None:
        self.connector = connector
        self.repository = repository
        self.request_budget = request_budget
        self.max_profile_requests = max_profile_requests
        self.requests = 0
        self._attempts = connector.attempts
        self.profiles = 0
        self.profile_failures = 0
        self._walk_stats: dict[str, dict[str, int]] = {}
        self.run_id = str(uuid.uuid4())
        self.incomplete = False

    def run(self, *, from_date: date, to_date: date) -> int:
        written = 0
        stop = False
        try:
            written += self._seed(from_date, to_date)
        except BudgetExhausted:
            logger.exception("Tech.eu request budget exhausted during seed")
            self.incomplete = True
            stop = True
        except TechEuError:
            logger.exception("Tech.eu seed failed; attempting independent change feeds")
            self.incomplete = True
        feeds = (
            ()
            if stop
            else (("rounds_changes", "rounds"), ("companies_changes", "companies"))
        )
        for walk, feed in feeds:
            try:
                written += self._changes(walk, feed)
            except BudgetExhausted:
                logger.exception(
                    "Tech.eu request budget exhausted; stopping collection"
                )
                self.incomplete = True
                break
            except TechEuError:
                logger.exception(
                    "Tech.eu feed failed; continuing independent feed=%s", feed
                )
                self.incomplete = True
        if self.requests < self.request_budget and not stop:
            written += self._hydrate()
        if self.repository.has_withdrawal_gap():
            logger.error("Tech.eu withdrawal coverage remains incomplete")
            self.incomplete = True
        logger.info(
            "Tech.eu collection status=%s run_id=%s requests=%d profiles=%d written=%d",
            "incomplete" if self.incomplete else "succeeded",
            self.run_id,
            self.requests,
            self.profiles,
            written,
        )
        logger.info(
            "Tech.eu request diagnostics attempts=%d retries=%d rate_limits=%d profile_failures=%d",
            self.connector.attempts,
            getattr(self.connector, "retries", 0),
            getattr(self.connector, "rate_limits", 0),
            self.profile_failures,
        )
        return written

    def _seed(self, from_date: date, to_date: date) -> int:
        version, cursor, complete, from_date, to_date = self.repository.prepare_seed(
            from_date, to_date
        )
        if complete:
            return 0
        total = 0
        seen: set[str] = {cursor} if cursor is not None else set()
        while True:
            page = self._request(
                lambda cursor=cursor: self.connector.seed(from_date, to_date, cursor)
            )
            self._guard_cursor(page, seen, "rounds_seed")
            records = tuple(
                (f"round-detail/{record.id}", record.payload) for record in page.records
            )
            written = self.repository.commit_page(
                walk="rounds_seed",
                expected_version=version,
                records=records,
                withdrawals=(),
                next_cursor=page.next_cursor,
                run_id=self.run_id,
                terminal=page.next_cursor is None,
            )
            total += written
            self._record_page(
                "rounds_seed",
                len(records),
                0,
                written,
                page.removed_complete,
                page.next_cursor is None,
            )
            version += 1
            if page.next_cursor is None:
                break
            seen.add(page.next_cursor)
            cursor = page.next_cursor
        return total

    def _changes(self, walk: str, feed: str) -> int:
        version, since, cursor = self.repository.prepare_changes(walk)
        started = datetime.now(UTC)
        total = 0
        seen: set[str] = {cursor} if cursor is not None else set()
        while True:
            page = self._request(
                lambda cursor=cursor: self.connector.changes(feed, since, cursor)
            )
            self._guard_cursor(page, seen, walk)
            prefix = "round" if feed == "rounds" else "company-summary"
            records = tuple(
                (f"{prefix}/{record.id}", record.payload) for record in page.records
            )
            withdrawal_prefix = (
                "round-withdrawal" if feed == "rounds" else "company-withdrawal"
            )
            withdrawals = tuple(
                (f"{withdrawal_prefix}/{row.id}", row.payload)
                for row in page.withdrawals
            )
            gap = since if not page.removed_complete else None
            written = self.repository.commit_page(
                walk=walk,
                expected_version=version,
                records=records,
                withdrawals=withdrawals,
                next_cursor=page.next_cursor,
                run_id=self.run_id,
                terminal=page.next_cursor is None,
                walk_started_at=started,
                withdrawal_gap_since=gap,
            )
            total += written
            self._record_page(
                walk,
                len(records),
                len(withdrawals),
                written,
                page.removed_complete,
                page.next_cursor is None,
            )
            version += 1
            if page.next_cursor is None:
                break
            seen.add(page.next_cursor)
            cursor = page.next_cursor
        return total

    def _hydrate(self) -> int:
        if self.max_profile_requests <= 0:
            return 0
        total = 0
        for company_id in self.repository.profile_candidates(self.max_profile_requests):
            if self.requests >= self.request_budget:
                break
            try:
                profile = self._request(
                    lambda company_id=company_id: self.connector.profile(company_id)
                )
            except BudgetExhausted:
                logger.exception("Tech.eu profile hydration reached request budget")
                self.incomplete = True
                break
            except TechEuError:
                self.profile_failures += 1
                logger.exception(
                    "Tech.eu profile hydration failed company_id=%s", company_id
                )
                continue
            if profile is None:
                self.profile_failures += 1
                logger.info("Tech.eu profile unavailable company_id=%s", company_id)
                continue
            self.profiles += 1
            total += self.repository.commit_profile(
                company_id=company_id, payload=profile.payload, run_id=self.run_id
            )
        return total

    def _record_page(
        self,
        walk: str,
        additions: int,
        withdrawals: int,
        written: int,
        coverage_complete: bool,
        terminal: bool,
    ) -> None:
        stats = self._walk_stats.setdefault(
            walk,
            {
                "pages": 0,
                "additions": 0,
                "withdrawals": 0,
                "written": 0,
                "unchanged": 0,
                "incomplete_coverage_pages": 0,
            },
        )
        stats["pages"] += 1
        stats["additions"] += additions
        stats["withdrawals"] += withdrawals
        stats["written"] += written
        stats["unchanged"] += max(0, additions + withdrawals - written)
        if not coverage_complete:
            stats["incomplete_coverage_pages"] += 1
        logger.info(
            "Tech.eu walk=%s page=%d terminal=%s additions=%d withdrawals=%d written=%d unchanged=%d incomplete_coverage_pages=%d",
            walk,
            stats["pages"],
            terminal,
            additions,
            withdrawals,
            written,
            max(0, additions + withdrawals - written),
            stats["incomplete_coverage_pages"],
        )

    def _request(self, operation):
        if self.requests >= self.request_budget:
            raise BudgetExhausted(
                "Tech.eu request budget exhausted; committed pages can be resumed"
            )
        self.connector.set_attempt_budget(
            self.connector.attempts + self.request_budget - self.requests
        )
        try:
            return operation()
        finally:
            self.requests += self.connector.attempts - self._attempts
            self._attempts = self.connector.attempts

    @staticmethod
    def _guard_cursor(page: TechEuPage, seen: set[str], walk: str) -> None:
        if page.next_cursor is not None and page.next_cursor in seen:
            raise RuntimeError(f"Tech.eu {walk} returned a repeated cursor")
