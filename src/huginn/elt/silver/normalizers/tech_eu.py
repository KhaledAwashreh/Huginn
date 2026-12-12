from datetime import UTC, date, datetime, time
from decimal import Decimal, InvalidOperation
from urllib.parse import urljoin, urlsplit

from huginn.elt.silver.models.tech_eu_observation import TechEuObservation
from huginn.elt.silver.normalizers.domain import normalize_domain

_GENERIC_PARTICIPANTS = frozenset(
    {
        "family offices",
        "individual investors",
        "private investors",
        "undisclosed",
        "unknown",
    }
)


def _source_url(payload: dict[str, object]) -> str | None:
    value = payload.get("pageUrl", payload.get("canonicalUrl", payload.get("url")))
    if not isinstance(value, str) or not value.strip():
        return None
    result = urljoin("https://funding.tech.eu/", value.strip())
    try:
        parsed = urlsplit(result)
        if parsed.scheme != "https" or parsed.hostname not in {
            "funding.tech.eu",
            "www.funding.tech.eu",
        }:
            return None
    except ValueError:
        return None
    return result


def _decimal(value: object) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        return None
    return amount if amount.is_finite() else None


def _text(payload: dict[str, object], key: str) -> str | None:
    value = payload.get(key)
    return value.strip() if isinstance(value, str) and value.strip() else None


def _sectors(payload: dict[str, object]) -> tuple[str, ...]:
    values = payload.get("sectors")
    if not isinstance(values, list):
        return ()
    return tuple(
        item.strip() for item in values if isinstance(item, str) and item.strip()
    )


def _participants(
    payload: dict[str, object],
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    values = payload.get("investors")
    if not isinstance(values, list):
        return (), ()
    participants = tuple(
        item.strip() for item in values if isinstance(item, str) and item.strip()
    )
    placeholders = tuple(
        item for item in participants if item.casefold() in _GENERIC_PARTICIPANTS
    )
    names = tuple(
        item for item in participants if item.casefold() not in _GENERIC_PARTICIPANTS
    )
    return names, placeholders


def _datetime(value: object) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        try:
            parsed = datetime.combine(date.fromisoformat(value), time.min)
        except ValueError:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def normalize_company(
    stable_id: str, payload: dict[str, object], observed_at: datetime
) -> TechEuObservation:
    website = payload.get("website")
    website = website.strip() if isinstance(website, str) and website.strip() else None
    name = payload.get("name")
    return TechEuObservation(
        provider_id=stable_id,
        input_kind=stable_id.partition("/")[0],
        name=name.strip() if isinstance(name, str) and name.strip() else None,
        website=website,
        website_host=normalize_domain(website) if website else None,
        event_at=None,
        source_ingested_at=_datetime(payload.get("createdAt")),
        observed_at=observed_at,
        payload=payload,
        source_url=_source_url(payload),
        description=_text(payload, "description"),
        sectors=_sectors(payload),
    )


def normalize_round(
    stable_id: str, payload: dict[str, object], observed_at: datetime
) -> TechEuObservation:
    company = payload.get("company")
    company_id = (
        company.get("id", "")
        if isinstance(company, dict)
        else payload.get("companyId", payload.get("company_id", ""))
    )
    stage_raw = _text(payload, "stage")
    named_participants, placeholders = _participants(payload)
    return TechEuObservation(
        provider_id=stable_id,
        input_kind=stable_id.partition("/")[0],
        name=(
            company.get("name")
            if isinstance(company, dict) and isinstance(company.get("name"), str)
            else payload.get("companyName")
            if isinstance(payload.get("companyName"), str)
            else None
        ),
        website=None,
        website_host=None,
        event_at=_datetime(payload.get("date", payload.get("occurredAt"))),
        source_ingested_at=_datetime(
            payload.get("createdAt", payload.get("ingestedAt"))
        ),
        observed_at=observed_at,
        payload={**payload, "companyId": company_id},
        source_url=_source_url(payload),
        stage_raw=stage_raw,
        stage_normalized=" ".join(stage_raw.casefold().split()) if stage_raw else None,
        amount_native=_decimal(payload.get("amountNative")),
        currency=_text(payload, "currency"),
        amount_eur=_decimal(payload.get("amountEur")),
        amount_eur_stored=_decimal(payload.get("amountEurStored")),
        publisher_domain=source.get("domain")
        if isinstance(source := payload.get("source"), dict)
        and isinstance(source.get("domain"), str)
        else None,
        publisher_tier=source.get("tier")
        if isinstance(source, dict) and isinstance(source.get("tier"), str)
        else None,
        provider_confidence=_text(payload, "confidence"),
        named_participants=named_participants,
        placeholder_participants=placeholders,
    )
