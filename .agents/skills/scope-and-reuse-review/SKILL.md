---
name: scope-and-reuse-review
description: Review a code diff against the user's goal and the existing repository structure. Use for scope creep, avoidable abstraction, duplication, or a requested simplification review.
---

# Review scope and reuse

Review the requested diff and its full changed file tree in read-only mode. Use the intended merge base and the approved behavior or product goal. Inspect the relevant existing implementations and normal call paths.

- Identify changes outside the approved scope and implementations that duplicate an existing usable service, model, query, or workflow. Explain what can be reused and which behavior must be preserved.
- Check whether related operations are split unnecessarily across files, classes, or payloads. Follow the repository's ownership and dependency rules. Keep explicit state, transactions, retries, provenance, and isolation when they are needed for correctness or operations.
- Flag new operational states, configuration, infrastructure, or abstractions when their complexity has a concrete cost and a smaller approach meets the goal. Evaluate the real code, schema, and behavior. File count alone does not establish a finding.
- Return the most actionable findings first. Include the file and line, the cost or consequence, the existing code or smaller approach, and the invariant it must preserve. State any missing evidence and distinguish follow-up ideas from findings in the diff.

When paired with native code review, focus this pass on scope, cohesion, reuse, and operational complexity. Return findings to the caller for validation and any authorized edits.
