---
name: build-task
description: Implement an agreed engineering change, verify it at its normal entry points, and review the resulting diff. Use for scoped tickets, fixes, or approved implementation slices.
---

# Build a scoped change

Use the approved issue, spec, or user request to identify the expected outcome, constraints, and observable completion checks. Follow the repository's ownership and verification rules. Resolve routine choices in scope and surface decisions that would change the requested behavior.

## Assign work by dependency

- The lead owns the contract, integration, and final result. Use independent read-only exploration or review when delegation is available and helps resolve distinct questions. Tell each agent its task, relevant paths or evidence, and the expected result. Ask for concise findings with references and checks.
- Sequence work that shares a migration, public contract, or mutable state. Give an independent patch its own worktree or clearly disjoint files. Confirm ownership before anyone starts editing. Ask the same implementer to handle a validated finding when its context is useful.
- The lead verifies delegated results and can continue independent work if an agent stalls. Include only the context needed for the delegated task.

## Implement and verify

- Trace the normal entry point and reuse existing behavior. For behavior changes, follow Huginn's TDD rule in `CLAUDE.md`: show the focused test failing for the expected reason, implement the smallest fix that passes, and run related coverage.
- Run the repository checks relevant to the change. Verify the actual outcome as well as the diff. Use disposable data and services for tests. Record commands, results, and gaps that affect the conclusion.
- Keep a short checkpoint for long work with the branch, decisions, last verified result, and remaining work. Store it where the repository expects local work notes.

## Review and repair

- Use the client's native review for meaningful changes. In Codex, run `codex review --uncommitted` or `codex review --base <ref>` for the intended diff. In Claude Code, request an independent review with the available agent tools. When independent review is unavailable, review the diff directly and report that limit.
- For a substantial or cross-layer change, use `$scope-and-reuse-review` or give an independent reviewer that brief. Use `huginn_scope_reviewer` in Codex or `huginn-scope-reviewer` in Claude Code when available.
- Reproduce or otherwise validate each actionable finding, repair it, and check related call sites for the same failure. Rerun the relevant checks and review the resulting delta. Reassess the underlying approach when repeated attempts produce the same failure.
- Complete the task when the acceptance checks support it. Report material issues still open, and use the user's authorization for commits, pushes, publishing, or production work.
