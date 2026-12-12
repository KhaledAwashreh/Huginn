from datetime import UTC, date, datetime

import pytest

from huginn.elt.ingestion.connectors.tech_eu import TechEuConnector
from huginn.elt.ingestion.tech_eu_errors import BudgetExhausted, TechEuError


class Response:
    def __init__(
        self, body: dict, status_code: int = 200, headers: dict[str, str] | None = None
    ) -> None:
        self._body = body
        self.status_code = status_code
        self.headers = headers or {}

    def json(self) -> dict:
        return self._body

    def raise_for_status(self) -> None:
        return None


class Client:
    def __init__(self, body: dict) -> None:
        self.body = body
        self.calls: list[tuple[str, dict, float]] = []

    def get(
        self, url: str, *, params: dict, timeout: float, allow_redirects: bool
    ) -> Response:
        self.calls.append((url, params, timeout))
        return Response(self.body)


class QueueClient:
    def __init__(self, responses: list[Response]) -> None:
        self.responses = responses
        self.calls: list[tuple[str, dict, float]] = []

    def get(
        self, url: str, *, params: dict, timeout: float, allow_redirects: bool
    ) -> Response:
        self.calls.append((url, params, timeout))
        return self.responses.pop(0)


def test_seed_preserves_raw_record_and_cursor() -> None:
    raw = {"id": "r-1", "date": None, "newField": 3}
    client = Client({"data": [raw], "nextCursor": "opaque/+="})
    page = TechEuConnector(client, deadline=10**12).seed(
        date(2026, 11, 7), date(2026, 12, 6), None
    )

    assert page.records[0].payload is raw
    assert page.next_cursor == "opaque/+="
    assert client.calls[0][1] == {
        "from": "2026-11-07",
        "to": "2026-12-06",
        "limit": "100",
    }


def test_changes_requires_created_at_and_retains_incomplete_withdrawals() -> None:
    client = Client(
        {
            "type": "rounds",
            "since": "2026-11-07T00:00:00.000Z",
            "data": [{"id": "r-1", "createdAt": "2026-11-08T01:00:00+01:00"}],
            "removed": [{"id": "r-2", "removedAt": None}],
            "removedComplete": False,
            "nextCursor": None,
        }
    )
    page = TechEuConnector(client, deadline=10**12).changes(
        "rounds", datetime(2026, 11, 7, tzinfo=UTC), None
    )

    assert page.records[0].created_at == datetime(2026, 11, 8, tzinfo=UTC)
    assert page.withdrawals[0].id == "r-2"
    assert page.withdrawals[0].payload == {"id": "r-2", "removedAt": None}
    assert page.removed_complete is False


def test_changes_rejects_addition_without_ingestion_time() -> None:
    client = Client(
        {
            "type": "companies",
            "since": "2026-11-07T00:00:00.000Z",
            "data": [{"id": "c-1"}],
            "removed": [],
            "removedComplete": True,
            "nextCursor": None,
        }
    )
    with pytest.raises(TechEuError, match="createdAt"):
        TechEuConnector(client, deadline=10**12).changes(
            "companies", datetime(2026, 11, 7, tzinfo=UTC), None
        )


def test_429_retry_after_respects_deadline(monkeypatch: pytest.MonkeyPatch) -> None:
    import huginn.elt.ingestion.connectors.tech_eu as module

    delays: list[float] = []
    monkeypatch.setattr(module.time, "monotonic", lambda: 1.0)
    monkeypatch.setattr(module.time, "sleep", delays.append)
    client = QueueClient(
        [
            Response({}, 429, {"Retry-After": "3"}),
            Response({"data": [], "nextCursor": None}),
        ]
    )
    connector = TechEuConnector(client, deadline=100.0)

    connector.seed(date(2026, 11, 7), date(2026, 12, 6), None)

    assert delays == [3.0, 2.0]
    assert connector.attempts == 2
    assert connector.retries == 1
    assert connector.rate_limits == 1


def test_profile_404_returns_none_and_omits_paging_limit() -> None:
    client = QueueClient([Response({}, 404)])

    result = TechEuConnector(client, deadline=10**12).profile("company/id")

    assert result is None
    assert client.calls[0][1] == {}
    assert client.calls[0][0].endswith("/companies/company%2Fid")


def test_attempt_budget_prevents_retry_from_exceeding_cap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import huginn.elt.ingestion.connectors.tech_eu as module

    monkeypatch.setattr(module.time, "monotonic", lambda: 1.0)
    monkeypatch.setattr(module.time, "sleep", lambda _seconds: None)
    client = QueueClient([Response({}, 429, {"Retry-After": "0"})])
    connector = TechEuConnector(client, deadline=100.0)
    connector.set_attempt_budget(1)

    with pytest.raises(BudgetExhausted, match="attempt budget"):
        connector.seed(date(2026, 11, 7), date(2026, 12, 6), None)

    assert connector.attempts == 1
    assert len(client.calls) == 1
