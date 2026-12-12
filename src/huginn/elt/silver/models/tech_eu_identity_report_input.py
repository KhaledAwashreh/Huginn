from datetime import datetime
from typing import Any, TypedDict


class TechEuBronzeReportRow(TypedDict):
    stable_id: str
    payload: dict[str, Any]
    observed_at: datetime
    content_hash: str


class GoldCompanyIdentityRow(TypedDict):
    id: str
    domain: str
    name: str
