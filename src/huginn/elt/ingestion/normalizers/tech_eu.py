"""Decode Tech.eu wire responses without network or persistence dependencies."""

from __future__ import annotations

from datetime import UTC, datetime

from huginn.elt.bronze.models.tech_eu_page import TechEuPage
from huginn.elt.bronze.models.tech_eu_record import TechEuRecord
from huginn.elt.ingestion.tech_eu_errors import TechEuError


def normalized_since(value: datetime) -> str:
    return (
        value.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    )


def decode_seed_page(body: dict) -> TechEuPage:
    records = tuple(decode_record(row) for row in _list(body, "data"))
    return TechEuPage(records, _cursor(body))


def decode_changes_page(body: dict, feed: str, since: str) -> TechEuPage:
    if body.get("type") != feed:
        raise TechEuError("Tech.eu changes response type does not match requested feed")
    if parse_utc(body.get("since")) != parse_utc(since):
        raise TechEuError("Tech.eu changes response since does not match request")
    if not isinstance(body.get("removedComplete"), bool):
        raise TechEuError("Tech.eu changes response requires boolean removedComplete")
    records = tuple(
        decode_record(row, require_created=True) for row in _list(body, "data")
    )
    withdrawals = tuple(decode_record(row) for row in _list(body, "removed"))
    return TechEuPage(records, _cursor(body), withdrawals, body["removedComplete"])


def decode_profile(body: dict | None, company_id: str) -> TechEuRecord | None:
    if body is None:
        return None
    if body.get("id") != company_id:
        raise TechEuError("Tech.eu profile identity does not match requested company")
    return TechEuRecord(company_id, body)


def parse_utc(value: object) -> datetime:
    if not isinstance(value, str):
        raise TechEuError("Tech.eu timestamp must be a string")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise TechEuError("Tech.eu timestamp is invalid") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise TechEuError("Tech.eu timestamp must include a timezone")
    return parsed.astimezone(UTC)


def _list(body: dict, key: str) -> list:
    value = body.get(key)
    if not isinstance(value, list):
        raise TechEuError(f"Tech.eu response {key!r} must be an array")
    return value


def _cursor(body: dict) -> str | None:
    if "nextCursor" not in body:
        raise TechEuError("Tech.eu response is missing nextCursor")
    cursor = body["nextCursor"]
    if cursor is not None and (not isinstance(cursor, str) or not cursor):
        raise TechEuError("Tech.eu nextCursor must be null or a non-empty string")
    return cursor


def decode_record(row: object, require_created: bool = False) -> TechEuRecord:
    if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"]:
        raise TechEuError("Tech.eu record must contain a non-empty string id")
    created = row.get("createdAt")
    parsed = parse_utc(created) if created is not None else None
    if require_created and parsed is None:
        raise TechEuError("Tech.eu change addition must contain UTC createdAt")
    return TechEuRecord(row["id"], row, parsed)
