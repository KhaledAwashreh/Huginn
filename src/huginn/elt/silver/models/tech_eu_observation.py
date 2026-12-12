from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class TechEuObservation:
    provider_id: str
    input_kind: str
    name: str | None
    website: str | None
    website_host: str | None
    event_at: datetime | None
    source_ingested_at: datetime | None
    observed_at: datetime
    payload: dict[str, object]
    source_url: str | None = None
    description: str | None = None
    sectors: tuple[str, ...] = ()
    stage_raw: str | None = None
    stage_normalized: str | None = None
    amount_native: Decimal | None = None
    currency: str | None = None
    amount_eur: Decimal | None = None
    amount_eur_stored: Decimal | None = None
    publisher_domain: str | None = None
    publisher_tier: str | None = None
    provider_confidence: str | None = None
    named_participants: tuple[str, ...] = ()
    placeholder_participants: tuple[str, ...] = ()

    @property
    def provider_company_id(self) -> str:
        company = self.payload.get("company")
        if isinstance(company, dict):
            value = company.get("id")
            if value is not None:
                return str(value)
        return str(
            self.payload.get(
                "companyId", self.payload.get("company_id", self.payload.get("id", ""))
            )
        )
