from __future__ import annotations

from dataclasses import dataclass

from huginn.elt.bronze.models.tech_eu_record import TechEuRecord


@dataclass(frozen=True)
class TechEuPage:
    records: tuple[TechEuRecord, ...]
    next_cursor: str | None
    withdrawals: tuple[TechEuRecord, ...] = ()
    removed_complete: bool = True
