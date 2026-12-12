from __future__ import annotations

import argparse
import csv
import json
import logging
import os
from collections import Counter
from pathlib import Path
from typing import Any

from huginn.elt.silver.repositories.tech_eu_identity_report_repository import (
    PostgresTechEuIdentityReportRepository,
)
from huginn.elt.silver.services.tech_eu_identity_report import build_recent_report

logger = logging.getLogger(__name__)
_PROJECT_ROOT = Path(__file__).resolve().parents[6]
_RUNTIME_ROOT = _PROJECT_ROOT / ".local-runtime"
if not _RUNTIME_ROOT.exists() and _PROJECT_ROOT.parent.name == ".worktrees":
    _RUNTIME_ROOT = _PROJECT_ROOT.parent.parent / ".local-runtime"
_DEFAULT_AUDIT = _RUNTIME_ROOT / "tech-eu-entity-resolution/cross-reference.csv"


def _audit_report(path: Path, verification_path: Path | None) -> dict[str, Any]:
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    counts = Counter(row.get("classification", "unclassified") for row in rows)
    exact = [row for row in rows if row.get("classification") == "exact_host"]
    strata = {
        label: [r for r in rows if r.get("classification") == label]
        for label in (
            "name_domain_diff_review",
            "registrable_domain_review",
            "shared_host_review",
            "repeated_provider_host_review",
            "no_hit_with_website",
            "no_hit_website_unavailable",
        )
    }
    verification = (
        json.loads(verification_path.read_text(encoding="utf-8"))
        if verification_path
        else {"records": []}
    )
    reviewed = {row["provider_id"]: row for row in verification.get("records", [])}
    for row in rows:
        evidence = reviewed.get(row["tech_id"])
        if evidence:
            row["identity_review"] = evidence
            row["reviewed_outcome"] = evidence["status"]
    review_counts = Counter(item["status"] for item in reviewed.values())
    shared_hosts = Counter(
        row.get("tech_host", "")
        for row in rows
        if row.get("classification") == "shared_host_review"
    )
    ambiguous_record_count = sum(
        row.get("classification") == "repeated_provider_host_review" for row in rows
    )
    verified_link_count = review_counts["verified_existing_link"]
    verified_new_count = review_counts["verified_potential_new"]
    return {
        "retained_sample_rows": len(rows),
        "classification_counts": dict(sorted(counts.items())),
        "exact_host_candidates": exact,
        "strata": {
            name: {"count": len(values), "records": values}
            for name, values in strata.items()
        },
        "reviewed_identity_counts": dict(sorted(review_counts.items())),
        "identity_outcome_counts": {
            "verified_existing_link_proposals": verified_link_count,
            "ambiguous_provider_records": ambiguous_record_count,
            "unverified_records": len(rows)
            - verified_link_count
            - ambiguous_record_count
            - verified_new_count,
            "verified_potential_new": verified_new_count,
        },
        "reviewed_identity_records": list(reviewed.values()),
        "regression_cases": verification.get("regression_cases", []),
        "shared_host_controls": dict(sorted(shared_hosts.items())),
        "verification_required": True,
        "warning": "No-hit and unavailable-website rows are unverified discovery leads, not verified new companies. Supply manually reviewed, attributed first-party evidence through --verification-path.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create a read-only Tech.eu identity report"
    )
    parser.add_argument("--audit-path", type=Path, default=_DEFAULT_AUDIT)
    parser.add_argument(
        "--output",
        type=Path,
        default=_RUNTIME_ROOT / "tech-eu-entity-resolution/phase-1-report.json",
    )
    parser.add_argument(
        "--audit-only",
        action="store_true",
        help="report retained audit without database access",
    )
    parser.add_argument(
        "--verification-path",
        type=Path,
        help="optional JSON mapping provider IDs to reviewed first-party evidence URLs",
    )
    args = parser.parse_args()
    report: dict[str, Any] = {
        "retained_audit": _audit_report(args.audit_path, args.verification_path)
    }
    if not args.audit_only:
        database_url = os.environ.get("HUGINN_DATABASE_URL")
        if not database_url:
            parser.error("HUGINN_DATABASE_URL is required unless --audit-only is set")
        repository = PostgresTechEuIdentityReportRepository(database_url)
        logger.info("Reading Tech.eu Bronze and Gold rows read-only")
        observations, companies = repository.load_report_data()
        report["disposable_recent_cohort"] = build_recent_report(
            observations,
            companies,
            report["retained_audit"]["reviewed_identity_records"],
        )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
