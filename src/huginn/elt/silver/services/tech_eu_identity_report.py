from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Any

from huginn.elt.silver.normalizers.domain import normalize_domain
from huginn.elt.silver.normalizers.tech_eu import normalize_company, normalize_round
from huginn.elt.silver.policies.tech_eu_identity import (
    has_name_lead,
    identity_outcome,
    is_shared_platform_host,
    names_compatible,
    summarize_identity,
)


def build_recent_report(
    observations: list[dict[str, Any]],
    companies: list[dict[str, Any]],
    verification_records: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    verification_records = verification_records or []
    verification_by_id = {
        str(item["provider_id"]): item for item in verification_records
    }
    now = datetime.now(UTC)
    tombstoned = {
        str(row["stable_id"]).partition("/")[2]
        for row in observations
        if str(row["stable_id"]).startswith("company-withdrawal/")
    }
    withdrawn_rounds = {
        str(row["stable_id"]).partition("/")[2]
        for row in observations
        if str(row["stable_id"]).startswith("round-withdrawal/")
    }
    domain_rows = [row for row in companies if isinstance(row.get("domain"), str)]
    domains = [normalize_domain(row["domain"]) for row in domain_rows]
    company_sources: dict[str, dict[str, Any]] = {}
    for source_row in observations:
        source_key = str(source_row["stable_id"])
        if not source_key.startswith(("company-summary/", "company-profile/")):
            continue
        source_payload = source_row.get("payload")
        if not isinstance(source_payload, dict):
            continue
        company_id = source_key.partition("/")[2]
        previous = company_sources.get(company_id)
        if previous is None or source_key.startswith("company-profile/"):
            company_sources[company_id] = source_row
    company_hosts = {
        company_id: normalized.website_host
        for company_id, source_row in company_sources.items()
        if isinstance(source_row.get("payload"), dict)
        for normalized in [
            normalize_company(
                str(source_row["stable_id"]),
                source_row["payload"],
                source_row.get("observed_at")
                if isinstance(source_row.get("observed_at"), datetime)
                else now,
            )
        ]
        if normalized.website_host
    }
    company_names = {
        company_id: source_row["payload"].get("name")
        for company_id, source_row in company_sources.items()
        if isinstance(source_row.get("payload"), dict)
    }
    report_rows: list[dict[str, Any]] = []
    for row in observations:
        stable_id, payload = str(row["stable_id"]), row["payload"]
        if not isinstance(payload, dict) or stable_id.split("/", 1)[0].endswith(
            "withdrawal"
        ):
            continue
        observed = row.get("observed_at")
        if not isinstance(observed, datetime):
            observed = now
        if stable_id.startswith(("company-summary/", "company-profile/")):
            normalized = normalize_company(stable_id, payload, observed)
        elif stable_id.startswith(("round/", "round-detail/")):
            normalized = normalize_round(stable_id, payload, observed)
        else:
            continue
        host = normalized.website_host
        if not host and normalized.provider_company_id in company_hosts:
            host = company_hosts[normalized.provider_company_id]
        profile_row = company_sources.get(normalized.provider_company_id)
        profile_payload = profile_row.get("payload", {}) if profile_row else {}
        candidates = [
            item
            for index, item in enumerate(domain_rows)
            if host and domains[index] == host
        ]
        claims = sum(
            1
            for candidate_host in company_hosts.values()
            if host and candidate_host == host
        )
        name_candidates = [
            item
            for item in domain_rows
            if has_name_lead(normalized.name, str(item.get("name", "")))
        ]
        other_provider_name_leads = [
            company_id
            for company_id, known_name in company_names.items()
            if company_id != normalized.provider_company_id
            and has_name_lead(normalized.name, str(known_name or ""))
        ]
        outcome = identity_outcome(host, [str(item["domain"]) for item in candidates])
        if is_shared_platform_host(host):
            outcome = "shared_platform_host"
        elif claims > 1:
            outcome = "ambiguous"
        elif outcome == "proposed_existing_link":
            outcome = "exact_host_candidate_unverified"
        review = verification_by_id.get(normalized.provider_company_id)
        is_withdrawn = (
            normalized.provider_company_id in tombstoned
            or stable_id.partition("/")[2] in withdrawn_rounds
        )
        if is_withdrawn:
            outcome = "withdrawn"
        elif (
            review
            and review.get("host") == host
            and claims <= 1
            and not is_shared_platform_host(host)
        ):
            status = review.get("status")
            evidence_urls = review.get("evidence_urls", [])
            verified_evidence_hosts = {
                normalize_domain(url)
                for url in evidence_urls
                if isinstance(url, str) and url.startswith(("https://", "http://"))
            }
            approved_redirect_hosts = set(review.get("verified_redirect_hosts", []))
            first_party_evidence = bool(
                host
                and (host in verified_evidence_hosts or host in approved_redirect_hosts)
            )
            if (
                status == "verified_existing_link"
                and len(candidates) == 1
                and claims == 1
                and first_party_evidence
                and (
                    names_compatible(
                        normalized.name, str(candidates[0].get("name", ""))
                    )
                    or review.get("allow_name_mismatch") is True
                )
            ):
                outcome = "verified_existing_link"
            elif (
                status == "verified_potential_new"
                and not candidates
                and not name_candidates
                and not other_provider_name_leads
                and claims == 1
                and company_names.get(normalized.provider_company_id) is not None
                and first_party_evidence
            ):
                outcome = "verified_potential_new"
            elif status in {"ambiguous_entity_scope", "pending_verification"}:
                outcome = str(status)
        payload = normalized.payload
        company = (
            payload.get("company") if isinstance(payload.get("company"), dict) else {}
        )
        if normalized.event_at is None:
            timing_evidence = "undated"
        elif normalized.event_at.date() > normalized.observed_at.date():
            timing_evidence = "future_event_date"
        elif (
            normalized.event_at.date()
            >= (normalized.observed_at - timedelta(days=30)).date()
        ):
            timing_evidence = "fresh_event"
        else:
            timing_evidence = "old_backfill"
        report_rows.append(
            {
                "provider_key": stable_id,
                "provider_company_id": normalized.provider_company_id,
                "name": normalized.name,
                "website": normalized.website,
                "profile_website": profile_payload.get("website")
                if isinstance(profile_payload, dict)
                else None,
                "website_host": host,
                "event_at": normalized.event_at.isoformat()
                if normalized.event_at
                else None,
                "source_ingested_at": normalized.source_ingested_at.isoformat()
                if normalized.source_ingested_at
                else None,
                "observed_at": normalized.observed_at.isoformat(),
                "source_hash": row.get("content_hash"),
                "company_profile_hash": profile_row.get("content_hash")
                if profile_row
                else None,
                "company_profile_source_url": normalize_company(
                    str(profile_row["stable_id"]),
                    profile_payload,
                    profile_row.get("observed_at")
                    if isinstance(profile_row.get("observed_at"), datetime)
                    else now,
                ).source_url
                if profile_row and isinstance(profile_payload, dict)
                else None,
                "company_profile_observed_at": profile_row.get(
                    "observed_at"
                ).isoformat()
                if profile_row and isinstance(profile_row.get("observed_at"), datetime)
                else None,
                "profile_reported_country": profile_payload.get("country")
                if isinstance(profile_payload, dict)
                else None,
                "profile_reported_city": profile_payload.get("city")
                if isinstance(profile_payload, dict)
                else None,
                "source_url": normalized.source_url,
                "event_date_precision": "date"
                if normalized.event_at and len(str(payload.get("date", ""))) == 10
                else "timestamp"
                if normalized.event_at
                else None,
                "timing_evidence": timing_evidence,
                "raw_stage": normalized.stage_raw,
                "normalized_stage": normalized.stage_normalized,
                "amount_native": str(normalized.amount_native)
                if normalized.amount_native is not None
                else None,
                "currency": normalized.currency,
                "amount_eur": str(normalized.amount_eur)
                if normalized.amount_eur is not None
                else None,
                "amount_eur_stored": str(normalized.amount_eur_stored)
                if normalized.amount_eur_stored is not None
                else None,
                "publisher_domain": normalized.publisher_domain,
                "publisher_tier": normalized.publisher_tier,
                "provider_confidence": normalized.provider_confidence,
                "named_participants": list(normalized.named_participants),
                "placeholder_participants": list(normalized.placeholder_participants),
                "description": normalized.description,
                "sectors": list(normalized.sectors),
                "reported_country": company.get("country")
                if company.get("country") is not None
                else payload.get("country"),
                "reported_city": company.get("city")
                if company.get("city") is not None
                else payload.get("city"),
                "outcome": outcome,
                "gold_candidates": candidates,
                "eligible_current": (
                    normalized.provider_company_id not in tombstoned
                    and stable_id.partition("/")[2] not in withdrawn_rounds
                ),
                "identity_evidence": None,
                "verification_urls": review.get("evidence_urls", []) if review else [],
                "identity_review_note": review.get("geography_note")
                if review
                else None,
            }
        )
    round_groups: dict[str, list[dict[str, Any]]] = {}
    for record in report_rows:
        if record["provider_key"].startswith(("round/", "round-detail/")):
            round_groups.setdefault(
                str(record["provider_key"]).partition("/")[2], []
            ).append(record)
    timing_events: list[dict[str, Any]] = []
    for records in round_groups.values():
        records.sort(
            key=lambda record: (
                record.get("event_at") is not None,
                record["provider_key"].startswith("round-detail/"),
            ),
            reverse=True,
        )
        selected = records[0]
        same_company = [
            record
            for record in records
            if record["provider_company_id"] == selected["provider_company_id"]
        ]
        delta_ingestion = next(
            (
                record["source_ingested_at"]
                for record in same_company
                if record["provider_key"].startswith("round/")
                and record["source_ingested_at"]
            ),
            None,
        )
        selected["selected_for_timing"] = True
        selected["timing_source_ingested_at"] = (
            delta_ingestion or selected["source_ingested_at"]
        )
        selected["source_observation_lineage"] = [
            {
                "provider_key": record["provider_key"],
                "source_hash": record["source_hash"],
            }
            for record in records
        ]
        timing_events.append(selected)
        for duplicate in records[1:]:
            duplicate["selected_for_timing"] = False
    identity_by_provider: dict[str, dict[str, Any]] = {}
    for record in report_rows:
        provider_id = str(record["provider_company_id"])
        previous = identity_by_provider.get(provider_id)
        if previous is None or (
            record["provider_key"].startswith("company-profile/")
            and not previous["provider_key"].startswith("company-profile/")
        ):
            identity_by_provider[provider_id] = record
    identity_records = list(identity_by_provider.values())
    return {
        "source": "tech_eu",
        "read_only": True,
        "counts": summarize_identity(identity_records),
        "verified_existing_links": sum(
            r["outcome"] == "verified_existing_link" for r in identity_records
        ),
        "ambiguous": sum(
            r["outcome"].startswith("ambiguous") for r in identity_records
        ),
        "unverified": sum("unverified" in r["outcome"] for r in identity_records),
        "verified_potential_new": sum(
            r["outcome"] == "verified_potential_new" for r in identity_records
        ),
        "funding_events_by_provider_id": len(timing_events),
        "round_observation_overlaps": sum(
            max(len(records) - 1, 0) for records in round_groups.values()
        ),
        "fresh_timing_events": sum(
            r["timing_evidence"] == "fresh_event" for r in timing_events
        ),
        "old_backfilled_events": sum(
            r["timing_evidence"] == "old_backfill" for r in timing_events
        ),
        "undated_events": sum(r["timing_evidence"] == "undated" for r in timing_events),
        "coverage": {
            "bronze_records": len(observations),
            "normalized_observations": len(report_rows),
            "unique_provider_companies": len(identity_by_provider),
            "company_profiles_or_summaries": len(company_sources),
            "records_by_input_kind": dict(
                sorted(
                    Counter(
                        record["provider_key"].partition("/")[0]
                        for record in report_rows
                    ).items()
                )
            ),
        },
        "records": report_rows,
    }
