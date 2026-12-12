from datetime import UTC, datetime

from huginn.elt.silver.services.tech_eu_identity_report import build_recent_report


def test_round_joins_company_by_provider_id_but_exact_host_remains_unverified():
    report = build_recent_report(
        [
            {
                "stable_id": "company-profile/co-1",
                "payload": {
                    "id": "co-1",
                    "name": "Example",
                    "website": "https://example.test",
                },
                "observed_at": datetime(2026, 12, 1, tzinfo=UTC),
            },
            {
                "stable_id": "round-detail/round-1",
                "payload": {
                    "id": "round-1",
                    "date": "2021-01-01",
                    "company": {"id": "co-1", "name": "Example"},
                },
                "observed_at": datetime(2026, 12, 1, tzinfo=UTC),
                "content_hash": "abc",
            },
        ],
        [{"id": "gold-1", "domain": "example.test", "name": "Example"}],
    )
    row = report["records"][1]
    assert row["website_host"] == "example.test"
    assert row["provider_company_id"] == "co-1"
    assert row["event_date_precision"] == "date"
    assert row["eligible_current"] is True
    assert row["outcome"] == "exact_host_candidate_unverified"


def test_withdrawals_mark_current_eligibility_without_hiding_raw_observations():
    report = build_recent_report(
        [
            {
                "stable_id": "company-profile/co-1",
                "payload": {"id": "co-1", "name": "Example"},
            },
            {"stable_id": "company-withdrawal/co-1", "payload": {"id": "co-1"}},
            {
                "stable_id": "round-detail/round-1",
                "payload": {"id": "round-1", "company": {"id": "co-1"}},
            },
            {"stable_id": "round-withdrawal/round-1", "payload": {"id": "round-1"}},
        ],
        [],
    )
    assert len(report["records"]) == 2
    assert [row["eligible_current"] for row in report["records"]] == [False, False]


def test_reviewed_identity_requires_unique_host_and_retains_source_lineage():
    report = build_recent_report(
        [
            {
                "stable_id": "company-profile/co-1",
                "payload": {
                    "id": "co-1",
                    "name": "Example",
                    "website": "https://example.test",
                },
                "content_hash": "profile-hash",
            },
            {
                "stable_id": "round-detail/r-1",
                "payload": {
                    "id": "r-1",
                    "date": "2021-01-01",
                    "company": {"id": "co-1", "name": "Example", "country": "Ireland"},
                    "amountNative": "10.25",
                    "currency": "USD",
                    "amountEur": "9.50",
                    "investors": ["Investor One"],
                    "source": {"domain": "publisher.test", "tier": "established"},
                    "confidence": "high",
                    "pageUrl": "https://funding.tech.eu/deals/r-1",
                },
                "content_hash": "round-hash",
                "observed_at": datetime(2026, 12, 1, tzinfo=UTC),
            },
        ],
        [{"id": "gold-1", "domain": "example.test", "name": "Example"}],
        [
            {
                "provider_id": "co-1",
                "host": "example.test",
                "status": "verified_existing_link",
                "evidence_urls": ["https://example.test/about"],
            }
        ],
    )
    profile, round_row = report["records"]
    assert profile["outcome"] == "verified_existing_link"
    assert profile["verification_urls"] == ["https://example.test/about"]
    assert round_row["outcome"] == "verified_existing_link"
    assert round_row["source_hash"] == "round-hash"
    assert round_row["source_url"] == "https://funding.tech.eu/deals/r-1"
    assert round_row["amount_native"] == "10.25"
    assert round_row["amount_eur"] == "9.50"
    assert round_row["event_date_precision"] == "date"
    assert round_row["reported_country"] == "Ireland"
    assert round_row["named_participants"] == ["Investor One"]
    assert round_row["publisher_tier"] == "established"


def test_evidence_cannot_override_provider_collision_or_withdrawal():
    report = build_recent_report(
        [
            {
                "stable_id": "company-profile/co-1",
                "payload": {
                    "id": "co-1",
                    "name": "Example",
                    "website": "https://example.test",
                },
            },
            {
                "stable_id": "company-profile/co-2",
                "payload": {
                    "id": "co-2",
                    "name": "Example Two",
                    "website": "https://example.test",
                },
            },
            {"stable_id": "company-withdrawal/co-2", "payload": {"id": "co-2"}},
        ],
        [{"id": "gold-1", "domain": "example.test", "name": "Example"}],
        [
            {
                "provider_id": "co-1",
                "host": "example.test",
                "status": "verified_existing_link",
                "evidence_urls": ["https://example.test/about"],
            },
            {
                "provider_id": "co-2",
                "host": "example.test",
                "status": "verified_existing_link",
                "evidence_urls": ["https://example.test/about"],
            },
        ],
    )
    records = {row["provider_company_id"]: row for row in report["records"]}
    assert records["co-1"]["outcome"] == "ambiguous"
    assert records["co-2"]["outcome"] == "withdrawn"
    assert records["co-2"]["eligible_current"] is False


def test_shared_host_review_cannot_promote_linkedin_and_verified_new_requires_one_source_claim():
    report = build_recent_report(
        [
            {
                "stable_id": "company-profile/linkedin",
                "payload": {
                    "id": "linkedin",
                    "name": "Example",
                    "website": "https://www.linkedin.com/company/example",
                },
            },
            {
                "stable_id": "company-profile/new-1",
                "payload": {
                    "id": "new-1",
                    "name": "Quark Optical",
                    "website": "https://quarkoptical.example",
                },
            },
        ],
        [],
        [
            {
                "provider_id": "linkedin",
                "host": "linkedin.com",
                "status": "verified_existing_link",
                "evidence_urls": ["https://www.linkedin.com/company/example"],
            },
            {
                "provider_id": "new-1",
                "host": "quarkoptical.example",
                "status": "verified_potential_new",
                "evidence_urls": ["https://quarkoptical.example/about"],
            },
        ],
    )
    records = {row["provider_company_id"]: row for row in report["records"]}
    assert records["linkedin"]["outcome"] == "shared_platform_host"
    assert records["new-1"]["outcome"] == "verified_potential_new"


def test_verified_new_is_rejected_when_gold_name_candidate_exists():
    report = build_recent_report(
        [
            {
                "stable_id": "company-profile/new-1",
                "payload": {
                    "id": "new-1",
                    "name": "Quark Optical",
                    "website": "https://quarkoptical.example",
                },
            }
        ],
        [{"id": "gold-1", "domain": "other.example", "name": "Quark Optical"}],
        [
            {
                "provider_id": "new-1",
                "host": "quarkoptical.example",
                "status": "verified_potential_new",
                "evidence_urls": ["https://quarkoptical.example/about"],
            }
        ],
    )
    assert report["records"][0]["outcome"] == "unverified_no_hit"


def test_round_delta_and_detail_observations_count_once_and_keep_delta_ingestion_time():
    observed = datetime(2026, 12, 1, tzinfo=UTC)
    report = build_recent_report(
        [
            {
                "stable_id": "company-profile/co-1",
                "payload": {
                    "id": "co-1",
                    "name": "Example",
                    "website": "https://example.test",
                },
                "observed_at": observed,
            },
            {
                "stable_id": "round/r-1",
                "payload": {
                    "id": "r-1",
                    "date": "2026-11-29",
                    "createdAt": "2026-11-20T10:00:00Z",
                    "company": {"id": "co-1", "name": "Example"},
                },
                "observed_at": observed,
            },
            {
                "stable_id": "round-detail/r-1",
                "payload": {
                    "id": "r-1",
                    "date": "2021-01-02",
                    "company": {"id": "co-1", "name": "Example"},
                },
                "observed_at": observed,
            },
        ],
        [],
    )
    assert report["funding_events_by_provider_id"] == 1
    assert report["round_observation_overlaps"] == 1
    selected = next(
        record for record in report["records"] if record.get("selected_for_timing")
    )
    assert selected["provider_key"] == "round-detail/r-1"
    assert selected["event_at"].startswith("2021-01-02")
    assert selected["timing_evidence"] == "old_backfill"
    assert selected["timing_source_ingested_at"] == "2026-11-20T10:00:00+00:00"
    assert len(selected["source_observation_lineage"]) == 2
