-- Tech.eu source-local collection progress; page writes and cursor updates share
-- one transaction. See add-tech-eu-discovery/source-contract.md.
CREATE SCHEMA IF NOT EXISTS ops;

CREATE TABLE IF NOT EXISTS ops.tech_eu_checkpoint (
    walk TEXT PRIMARY KEY CHECK (walk IN ('rounds_seed', 'rounds_changes', 'companies_changes')),
    version BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    seed_from_date DATE,
    seed_to_date DATE,
    seed_completed_at TIMESTAMPTZ,
    walk_since TIMESTAMPTZ,
    walk_started_at TIMESTAMPTZ,
    next_cursor TEXT,
    completed_through TIMESTAMPTZ,
    withdrawal_gap_since TIMESTAMPTZ,
    CONSTRAINT tech_eu_seed_state CHECK (
        (walk = 'rounds_seed' AND seed_from_date IS NOT NULL AND seed_to_date IS NOT NULL)
        OR (walk <> 'rounds_seed' AND seed_from_date IS NULL AND seed_to_date IS NULL)
    )
);
