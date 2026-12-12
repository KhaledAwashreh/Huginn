from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class TechEuRecord:
    id: str
    payload: dict[str, Any]
    created_at: datetime | None = None
