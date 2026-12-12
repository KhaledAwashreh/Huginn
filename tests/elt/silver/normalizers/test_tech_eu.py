from datetime import UTC, datetime

from huginn.elt.silver.normalizers.tech_eu import normalize_company, normalize_round


def test_normalize_company_uses_observation_time_and_host():
    item = normalize_company(
        "company-profile/42",
        {"id": 42, "name": "Acme", "website": "https://www.acme.example/path"},
        datetime(2026, 12, 1, tzinfo=UTC),
    )
    assert item.provider_company_id == "42"
    assert item.website_host == "acme.example"
    assert item.event_at is None
    assert item.observed_at == datetime(2026, 12, 1, tzinfo=UTC)


def test_round_keeps_event_and_ingestion_times_separate():
    item = normalize_round(
        "round-detail/9",
        {
            "id": 9,
            "companyId": 42,
            "date": "2021-03-04",
            "createdAt": "2026-11-30T12:00:00Z",
        },
        datetime(2026, 12, 1, tzinfo=UTC),
    )
    assert item.event_at == datetime(2021, 3, 4, tzinfo=UTC)
    assert item.source_ingested_at == datetime(2026, 11, 30, 12, tzinfo=UTC)
    assert item.observed_at == datetime(2026, 12, 1, tzinfo=UTC)


def test_round_normalizes_attributed_source_fields_without_losing_amount_precision():
    item = normalize_round(
        "round/9",
        {
            "id": 9,
            "date": "2026-11-28",
            "url": "/deals/9",
            "stage": " Series   A ",
            "amountNative": "123456789.123456789",
            "amountEur": "100.123456789",
            "amountEurStored": "100.12",
            "currency": "USD",
            "source": {"domain": "publisher.example", "tier": "established"},
            "confidence": "high",
            "investors": ["First VC", "Family Offices"],
        },
        datetime(2026, 12, 1, tzinfo=UTC),
    )
    assert item.source_url == "https://funding.tech.eu/deals/9"
    assert item.stage_raw == "Series   A"
    assert item.stage_normalized == "series a"
    assert str(item.amount_native) == "123456789.123456789"
    assert str(item.amount_eur) == "100.123456789"
    assert str(item.amount_eur_stored) == "100.12"
    assert item.publisher_domain == "publisher.example"
    assert item.named_participants == ("First VC",)
    assert item.placeholder_participants == ("Family Offices",)
