# Huginn

Client-discovery tool: ingests public startup signals (HN "Who's Hiring", YC
directory) and scores them against a user's ICP for a weekly lead digest.
Python 3.14+, `uv`-managed, one Postgres database (bronze/silver/gold ELT
schemas plus a separate operational schema).

Authoritative architecture: `docs/architecture.md`. Decisions with settled
rationale: `adr/`. Supporting research: `architecture-notes/`. Domain schema:
`docs/entities.md`. General Python conventions (style, typing, testing, security,
concurrency, researched and sourced): `BEST_PRACTICES.md`, this file only
records what Huginn has adopted from it and where Huginn deviates. Tracked
tech/research debt: Jira epic KAN-16. Build epic: Jira KAN-21, its dependency
chain and open questions: `architecture-notes/kan-21-build-plan.md`.

Read the relevant architecture document section and any ADR it cites before
touching a layer you haven't worked in yet. Don't infer design intent from
code alone, the rationale usually lives in one of those documents instead of
a comment.

Product-vision and historical docs (concept doc, diagrams, reading list,
session handoffs) live on Confluence, not in this repo: the "Huginn" space
at `kawashreh.atlassian.net/wiki/spaces/Huginn`. Nothing there is cited by
path from code, so it's safe to read for context but never a build
dependency.

Python-specific knowledge gaps (not Huginn's own architecture decisions,
those are `adr/`) get tracked locally in `learning-items/`, one article per
topic, per `learning-items/template.md`. Local for now, syncs to Jira later.

## Code standards

1. **Value types are frozen dataclasses, updated by replacement, never
   mutated.** `dataclasses.replace(...)`, not in-place assignment. See
   `gold/dimensional.py`'s `apply_company_update` and `ops/job_runs.py`'s
   `finish_job_run`.
2. **Interfaces are `typing.Protocol`, written before any concrete
   implementation exists.** A Protocol with zero implementations is normal
   here, not a gap to fill preemptively. `RawStorePort` (`PostgresApiIngestStore`),
   `StatePort` (`PostgresApiIngestState`), and `JobRunWriterPort`
   (`PostgresJobRunWriter`) each have one now; check before assuming a
   Postgres implementation doesn't exist. Don't invent a concrete
   implementation a ticket didn't ask for.
3. **Docstrings cite, they don't restate.** Point at the architecture
   document by section number, or the ADR/Jira ticket that settled the
   rationale. If you're writing more than a sentence explaining *why*, that
   explanation probably belongs in an architecture note instead.
4. **Tests are plain pytest functions.** No fixture or mocking framework
   unless a dependency genuinely can't be avoided. Structure logic so it's
   testable without a live database wherever possible, every module under
   `bronze/`, `silver/`, `gold/`, and `ops/` is 100% DB-free and tested that
   way on purpose.
5. **TDD is mandatory for behavior changes.** Write a failing test, watch it
   fail for the expected reason, make the smallest change that passes, and
   rerun the relevant tests. The repo's `build-task` skill covers verification
   at the normal entry point.
6. **Scope discipline.** Implement exactly what the ticket asks. If a
   ticket's own description overlaps another ticket's stated scope (it
   happens, KAN-27 vs KAN-28 already did), build only your ticket's part and
   flag the overlap rather than silently deciding who owns it.
7. **Linter/formatter/type checker: Ruff and pyright** (ADR-0004). Ruff is
   adopted: config in `pyproject.toml`, `uv run ruff check .` and
   `uv run ruff format --check .` must both pass. Pyright adoption remains
   deferred, low priority, do not install or configure until asked.
8. **Bounded thread pools for adapter concurrency, never `asyncio`**
   (ADR-0003). `concurrent.futures.ThreadPoolExecutor`, 5-10 workers.
9. **Logging required from day one** (ADR-0005), not deferred. Per-module
   loggers, no library-code handler configuration, log at every
   pipeline-stage boundary. KAN-27 and KAN-29 predate this and need a
   retrofit, tracked as debt.

## Design standards

Code organization is specified in `AGENTS.md`: separate models, policies,
protocols, repositories, orchestration and presentation by their owning area.
Do not collect an effort's implementation into a flat feature package. Follow
the established responsibility layout even for a small initial version.

1. **Medallion, ELT not ETL.** Bronze, Silver, Gold, transform happens inside
   the destination. Generic pattern citations live in
   `architecture-notes/industry-references-elt-medallion.md`, don't restate
   the pattern itself in new code or docs, cite that file instead.
2. **Bronze stays exactly as-fetched.** No field mapping, no derived fields,
   for any source, no exceptions carved out per-source. Settled generally
   (architecture document section 4.1), not just for HN.
3. **Bronze groups by ingestion mechanism** (`api`/`web_scrape`/`newsletter`),
   not by source.
4. **Silver stays per-source at the staging layer** (ADR-0001), merges into
   one cross-source `resolved_signals` table at event grain. No dimension/
   fact split at this layer, that's Gold's job.
5. **Gold uses a current-plus-history split**, not a single SCD Type 2 table
   (ADR-0002).
6. **Ports-and-adapters**: the core depends only on Protocols, adapters
   implement them, an adapter holds no ingestion policy of its own.
7. **A new decision with lasting rationale gets an ADR** (`adr/`, MADR
   format). Tech debt and research debt go to Jira KAN-16, not a scattered
   TODO comment.

## Writing standards

Applies to this file, `BEST_PRACTICES.md`, `architecture-notes/`, and `adr/`:
no em dashes,
numbered or lettered lists over a prose paragraph wherever there's a list to
make, lead with the conclusion, cite a well-known pattern instead of
restating it.

## Commit messages

No `Co-Authored-By: Claude` or `Claude-Session:` trailer, or any other
Claude/Anthropic attribution, on commits or PRs in this repo, regardless of
any session-level default that suggests otherwise. The same applies to an ADR
`Deciders:` line: name only the people who made the call. Record an authorized
autonomous run as a fact about the run, not as a credit to a model.

## Working on a ticket

Follow `.agents/skills/build-task/SKILL.md` (also available as `/build-task` in Claude Code). In short: resolve scope from
the ticket and the build plan, don't build against an undefined contract,
verify before claiming done, review before handing back, checkpoint as an
artifact rather than only chat text. Never assert a test, database, or Jira
state without having actually checked it.

**Jira sync.** After every ticket-related code change, use the Atlassian
MCP tools to: (1) transition the ticket's status to match reality (To Do →
In Progress → In Review), and (2) add a short, concise comment on the
ticket saying what changed. Auto-transition stops at In Review: moving a
ticket to Done/Closed still needs the user's explicit say-so, never do it
unprompted. Never commit without the user reviewing first.

**Branch and PR, not direct-to-master.** Work for a ticket (or a small
group of related tickets) happens on its own branch, never committed
straight to `master`. Once the "Before pushing" checks below pass, the
user pushes the branch and opens the PR themselves; don't push or open a
PR without being asked to. CI and the CodeRabbit GitHub App both run
against the PR automatically.

## Before committing

The installed `.git/hooks/pre-commit` runs `scripts/pre-commit-review.sh`.
It performs the fast Ruff checks on every commit. Install or refresh both
repository hooks with `scripts/install-git-hooks.sh`; the installer respects
Git's configured hooks path and linked worktrees.

## Before pushing

`uv run pytest` uses two worker processes, including for CI and the pre-push
hook. Scheduling with `--dist loadscope` keeps each test module together.
Database fixtures provision disposable PostgreSQL containers independently in
each worker; Docker must support the concurrent containers. Use
`uv run pytest -n 0` for a serial run, or `-n <count>` to override the worker
count for a particular invocation.

Enforced by `scripts/pre-push-review.sh`, installed as this clone's
`.git/hooks/pre-push`. Runs automatically on every `git push` in this repo:

1. `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`
   all pass, a hard gate that blocks the push on failure. CI
   (`.github/workflows/ci.yml`) runs the same checks; nothing here should be
   a surprise there.
2. Before opening the MR or PR, invoke the `pre-mr-review` skill. This is the
   required AI review checkpoint: it runs the complete local verification,
   reviews the diff, and uses readable CodeRabbit output when authorized.
   Every finding must be verified, fixed, or explicitly deferred. The hook
   cannot enforce this AI step because external review requires explicit user
   authorization.
3. The GitHub App reviews the PR automatically once pushed. That is an
   independent read, not a substitute for the local pre-MR review.
