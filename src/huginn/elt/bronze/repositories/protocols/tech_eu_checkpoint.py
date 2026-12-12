"""Checkpoint-aware Bronze page persistence contract."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Protocol


class TechEuCheckpointPort(Protocol):
    def prepare_seed(
        self, from_date: date, to_date: date
    ) -> tuple[int, str | None, bool, date, date]: ...
    def prepare_changes(self, walk: str) -> tuple[int, datetime, str | None]: ...
    def commit_page(
        self,
        *,
        walk: str,
        expected_version: int,
        records: tuple[tuple[str, dict[str, Any]], ...],
        withdrawals: tuple[tuple[str, dict[str, Any]], ...],
        next_cursor: str | None,
        run_id: str,
        terminal: bool,
        walk_started_at: datetime | None = None,
        withdrawal_gap_since: datetime | None = None,
    ) -> int: ...
    def profile_candidates(self, limit: int) -> tuple[str, ...]: ...
    def commit_profile(
        self, *, company_id: str, payload: dict[str, Any], run_id: str
    ) -> int: ...
    def has_withdrawal_gap(self) -> bool: ...
