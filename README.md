# Huginn

Client-discovery tool for independent service providers. Ingests public startup signals (hiring, funding) and scores them against a user's ICP to produce a weekly lead digest.

Architecture: `docs/architecture.md`. Decision records: `adr/`. Research backing the design: `architecture-notes/`. Domain schema: `docs/entities.md` and `db/schema/`. See the [management foundation runbook](docs/management-foundation.md) for local bootstrap. Tracked tech debt and research debt, plus the ELT build epic: Jira project KAN (epics KAN-16 and KAN-21).

## Status

Ingestion and the Bronze write path are implemented for HN, YC, OpenCorporates, and EU-Startups. Silver (per-source staging plus cross-source resolution) and Gold (the `Company` dimension and `CompanySignal` fact) are implemented and covered by unit and integration tests for HN, YC, and EU-Startups through the pipeline entrypoint below. OpenCorporates is not yet wired into Silver/Gold. Research recommendation ranking and detailed feedback are implemented. A simple opt-in weekly SMTP digest reuses that ranking; see the [digest setup guide](docs/weekly-digest.md) for provider configuration and scheduling.

## Run with Docker Compose

```sh
python3 scripts/configure-compose.py
docker compose up -d --build --wait
```

Open <http://localhost:8080>. Founder administrators `Khaled` and `Craig` have
separate randomly generated passwords saved privately in `.env`. Usernames are
case-insensitive. Signup verification emails appear at <http://localhost:8026>.
This starts a separate persistent database plus the app and workers. See the
[Compose guide](docs/docker-compose.md) for configuration, admin access, backups,
existing-data import and weekly scheduling.

Prospects are hidden by default. To restore the page and the recommendation save
action, set `VITE_HUGINN_PROSPECTS_ENABLED=true` when building the frontend. For
a local Compose build, put it in `.env` and rebuild the image.

## Setup

Requires Python 3.14+ and [uv](https://docs.astral.sh/uv/).

```
uv sync
cp .env.example .env  # set HUGINN_DATABASE_URL and HUGINN_YC_ALGOLIA_API_KEY
psql "$HUGINN_DATABASE_URL" -f db/schema/00_extensions.sql -f db/schema/ops.sql -f db/schema/bronze.sql -f db/schema/kan-83-eu-startups-discovery.sql -f db/schema/silver.sql -f db/schema/gold.sql -f db/schema/operational.sql
uv run pytest
```

## Agent workflows

Start Claude Code or Codex at the repository root. Both use the same Huginn
standards in `AGENTS.md` and `CLAUDE.md`. Shared skill instructions live in
`.agents/skills` or `.claude/skills`. The other client has an entry point
that reads the same instructions.

| Task | Claude Code | Codex |
| --- | --- | --- |
| Draft an engineering ticket or QA handoff | `/technical-writing` | `$technical-writing` |
| Explore or stress-test a design | `/openspec-explore`, `/grilling` | `$openspec-explore`, `$grilling` |
| Draft or revise an OpenSpec change | `/openspec-propose`, `/openspec-update-change` | `$openspec-propose`, `$openspec-update-change` |
| Implement and test agreed scope | `/build-task`, `/openspec-apply-change` | `$build-task`, `$openspec-apply-change` |
| Design and verify a frontend change | `/frontend-design` | `$frontend-design` |
| Review scope or check branch readiness | `/scope-and-reuse-review`, `/pre-mr-review` | `$scope-and-reuse-review`, `$pre-mr-review` |
| Sync or archive a completed OpenSpec change | `/openspec-sync-specs`, `/openspec-archive-change` | `$openspec-sync-specs`, `$openspec-archive-change` |

The OpenSpec entry points were generated with CLI 2.4.2. Install it with
`npm install -g @fission-ai/openspec@2.4.2`. To refresh them during a tooling
upgrade, run `openspec update --dry-run`, then `openspec update`, and review
the diff. Claude Code reads them through links into `.agents/skills`.
Keep Huginn's context in `openspec/config.yaml`.

Install RTK for the shell command convention and run
`scripts/install-git-hooks.sh` to install the repository's local checks. The
Huginn scope reviewer is available as `huginn-scope-reviewer` in Claude Code
and `huginn_scope_reviewer` in Codex when the client supports project agents.
Configure Jira access in the client if you need to publish tickets. Keep
credentials, session state, and work notes local.

## Running the pipeline

```
uv run python -m huginn.elt
```

Runs the full pipeline once: HN, YC, and EU-Startups ingestion through Bronze, Silver staging and resolution, and Gold, in dependency order, recording one row per stage per run in `ops.job_runs` (`adr/0014-pipeline-entry-point-and-stage-failure-policy.md`). A stage runs only if every stage it depends on succeeded; an unrelated stage's failure does not block it (dependency-aware skip-on-failure, same default as dbt's `dbt run`/`dbt build` and Airflow's `all_success` trigger rule). OpenCorporates is not included in this entrypoint yet.

No orchestration framework at this scale (Jira KAN-9 tracks any future upgrade past cron): schedule it with a plain crontab entry, redirecting output since library code does not configure logging itself (`adr/0005-logging-required-from-day-one.md`, the entrypoint owns that via `logging.basicConfig`):

```
0 9 * * * cd /path/to/Huginn && /path/to/uv run python -m huginn.elt >> /var/log/huginn-pipeline.log 2>&1
```

## Running ingestion only

```
uv run python -m huginn.elt.ingestion
```

Fetches HN, YC, and OpenCorporates once and writes to Bronze only, recording a row per source per run in `ops.job_runs`. One source failing does not abort the others (`IngestionService`, architecture document section 5). EU-Startups uses its source-specific discovery command: `uv run python -m huginn.elt.ingestion eu-startups-discovery`.

## Running the management foundation

The management module exposes health and database-readiness probes, sessions,
self-service User/Profile access, and owner-scoped offering, ICP, and strategy
CRUD. Bootstrap a dedicated development database and run the local server
through the [module entrypoint](src/huginn/management/__main__.py) with
`python -m huginn.management`. The management foundation runbook has the
complete schema order, environment, probe commands, implemented contract, and
owner-administration CLI, and the layered package architecture.

## Layout

```
src/huginn/
    elt/
        __main__.py   CLI entrypoint for the full pipeline (`python -m huginn.elt`)
        ingestion/   ports (ApiSourcePort, RawStorePort, StatePort), IngestionService,
                     per-source adapters, __main__.py (ingestion-only CLI entrypoint)
    bronze/           content-hash watermarking, Postgres-backed RawStorePort/StatePort
    silver/           entity resolution
    gold/             Company/CompanyHistory current-plus-history update logic
    ops/              job_runs domain model, Postgres-backed JobRunWriterPort
    management/       presentation, application, domain, persistence, security,
                      FastAPI composition and config,
                      __main__.py (local development server entrypoint)
    config.py         environment-based configuration
db/schema/            hand-written DDL, one file per layer
tests/                mirrors src/huginn/
```
