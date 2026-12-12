from __future__ import annotations

import logging
import random
import time
from datetime import UTC, date, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import quote

import requests

from huginn.elt.bronze.models.tech_eu_page import TechEuPage
from huginn.elt.bronze.models.tech_eu_record import TechEuRecord
from huginn.elt.ingestion.normalizers.tech_eu import (
    decode_changes_page,
    decode_profile,
    decode_seed_page,
    normalized_since,
)
from huginn.elt.ingestion.tech_eu_errors import BudgetExhausted, TechEuError

logger = logging.getLogger(__name__)
BASE_URL = "https://funding.tech.eu/api/v1"
PAGE_SIZE = 100
REQUEST_TIMEOUT = 20.0
MIN_START_INTERVAL = 2.0
MAX_ATTEMPTS = 3


class TechEuConnector:
    def __init__(self, client: requests.Session, *, deadline: float) -> None:
        self._client = client
        self._deadline = deadline
        self._attempt_budget: int | None = None
        self._last_start: float | None = None
        self._quota_wait_until: float | None = None
        self.attempts = 0
        self.retries = 0
        self.rate_limits = 0

    def set_attempt_budget(self, total_attempts: int | None) -> None:
        """Set an absolute cap for this connector's total HTTP attempts."""
        self._attempt_budget = total_attempts

    def seed(self, from_date: date, to_date: date, after: str | None) -> TechEuPage:
        body = self._get(
            "/rounds", {"from": from_date.isoformat(), "to": to_date.isoformat()}, after
        )
        return decode_seed_page(body)

    def changes(self, feed: str, since: datetime, after: str | None) -> TechEuPage:
        if feed not in {"rounds", "companies"}:
            raise ValueError(f"unsupported Tech.eu change feed: {feed!r}")
        normalized = normalized_since(since)
        body = self._get("/changes", {"type": feed, "since": normalized}, after)
        return decode_changes_page(body, feed, normalized)

    def profile(self, company_id: str) -> TechEuRecord | None:
        body = self._get(f"/companies/{quote(company_id, safe='')}", {}, None)
        if body is None:
            return None
        return decode_profile(body, company_id)

    def _get(self, path: str, params: dict[str, str], after: str | None) -> dict | None:
        query = dict(params)
        if path in {"/rounds", "/changes"}:
            query["limit"] = str(PAGE_SIZE)
        if after is not None:
            query["after"] = after
        url = f"{BASE_URL}{path}"
        for attempt in range(MAX_ATTEMPTS):
            if (
                self._attempt_budget is not None
                and self.attempts >= self._attempt_budget
            ):
                raise BudgetExhausted("Tech.eu request attempt budget exhausted")
            self._pace()
            self.attempts += 1
            try:
                response = self._client.get(
                    url,
                    params=query,
                    timeout=min(
                        REQUEST_TIMEOUT, max(0.001, self._deadline - time.monotonic())
                    ),
                    allow_redirects=False,
                )
                self._check_quota(response)
                if response.status_code == 429:
                    self.rate_limits += 1
                    raise _Retryable(response.headers.get("Retry-After"))
                if response.status_code >= 500:
                    raise _Retryable(None)
                if response.status_code == 404 and path.startswith("/companies/"):
                    return None
                if 300 <= response.status_code < 400:
                    raise TechEuError("Tech.eu redirects are not followed")
                response.raise_for_status()
                try:
                    body = response.json()
                except requests.exceptions.JSONDecodeError as exc:
                    raise TechEuError("Tech.eu returned invalid JSON") from exc
                if not isinstance(body, dict):
                    raise TechEuError("Tech.eu response must be a JSON object")
                return body
            except (requests.Timeout, requests.ConnectionError, _Retryable) as exc:
                if attempt + 1 >= MAX_ATTEMPTS:
                    raise TechEuError(
                        f"Tech.eu request failed after {MAX_ATTEMPTS} attempts"
                    ) from exc
                self.retries += 1
                delay = _retry_delay(exc, attempt)
                if time.monotonic() + delay >= self._deadline:
                    raise BudgetExhausted(
                        "Tech.eu retry would exceed collection deadline"
                    ) from exc
                time.sleep(delay)
            except requests.RequestException as exc:
                raise TechEuError(
                    f"Tech.eu HTTP request failed ({type(exc).__name__})"
                ) from exc
        raise AssertionError("unreachable")

    def _pace(self) -> None:
        pace_wait = (
            0.0
            if self._last_start is None
            else max(0.0, MIN_START_INTERVAL - (time.monotonic() - self._last_start))
        )
        quota_wait = (
            0.0
            if self._quota_wait_until is None
            else max(0.0, self._quota_wait_until - time.monotonic())
        )
        wait = max(pace_wait, quota_wait)
        if time.monotonic() + wait >= self._deadline:
            raise BudgetExhausted(
                "Tech.eu request cannot start within collection deadline"
            )
        if wait:
            time.sleep(wait)
        self._last_start = time.monotonic()

    def _check_quota(self, response: requests.Response) -> None:
        remaining = response.headers.get(
            "X-RateLimit-Remaining"
        ) or response.headers.get("RateLimit-Remaining")
        reset = response.headers.get("X-RateLimit-Reset") or response.headers.get(
            "RateLimit-Reset"
        )
        if remaining is None or reset is None:
            return
        try:
            if int(remaining) <= 0:
                reset_at = float(reset)
                delay = max(0.0, reset_at - time.time())
                self._quota_wait_until = max(
                    self._quota_wait_until or 0.0, time.monotonic() + delay
                )
        except ValueError:
            logger.warning("Ignoring malformed Tech.eu quota headers")


class _Retryable(Exception):
    def __init__(self, retry_after: str | None) -> None:
        self.retry_after = retry_after


def _retry_delay(exc: Exception, attempt: int) -> float:
    if isinstance(exc, _Retryable) and exc.retry_after:
        try:
            return max(0.0, float(exc.retry_after))
        except ValueError:
            try:
                return max(
                    0.0,
                    (
                        parsedate_to_datetime(exc.retry_after) - datetime.now(UTC)
                    ).total_seconds(),
                )
            except TypeError, ValueError:
                pass
    return min(8.0, 2**attempt) + random.uniform(0.0, 0.25)
