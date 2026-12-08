---
name: frontend-design
description: Design and implement web interfaces with intentional visual direction, coherent components, and usable interaction states. Use for new pages, application shells, dashboards, forms, or meaningful UI redesigns. Work within the requested stack and existing design system; ordinary backend work and isolated nonvisual fixes do not need this skill.
license: Apache-2.0; see LICENSE.txt
---

# Frontend Design

Adapted for Codex on 2026-10-08 from the Anthropic `frontend-design` skill distributed through `claude-plugins-official`. Modified to support existing applications, practical UX, component libraries, and Codex verification. Source license retained in LICENSE.txt. Additional design-reference links are in [references/design-system.md](references/design-system.md).

Deliver an interface whose structure and visual choices serve its audience and task. Distinctiveness should emerge from useful product details, rather than compulsory novelty. A configuration console can be restrained; a marketing page may need a memorable visual opening. Do not invent a client history, brand preference, or requirement for aesthetic risk.

## Establish the brief from evidence

- Inspect the relevant product definitions, current routes, API contracts, existing components, styles, and repository instructions. Preserve established navigation and vocabulary unless redesign is requested.
- Identify who uses the screen, what they need to accomplish, and which data and actions are actually available. Distinguish user and administrator workflows.
- Respect the requested scope: an advice or wireframe request is not permission to implement. An implementation request permits routine design decisions within that scope; do not add an approval ceremony for each choice.
- Ask only about unresolved decisions that materially affect the result. Otherwise state reasonable assumptions and continue authorized work.
- Use the selected framework and component library. Do not switch stacks, add a second application server, or replace a design system solely for visual preference.

## Choose a compact visual direction

Before substantial implementation, establish a small, task-specific plan:

- **Structure:** navigation, content hierarchy, primary action, and reading order. A short ASCII wireframe is useful when layout is uncertain.
- **Color:** semantic surface, text, border, action, and status tokens, with actual values or references to existing tokens. Maintain contrast in normal, selected, disabled, and focus states.
- **Type:** a legible family and deliberate scale, weights, line height, and line lengths. Use existing fonts when suitable; one family is sufficient. Do not require decorative display typography in operational screens.
- **Geometry:** spacing rhythm, content widths, density, and purposeful border, radius, and elevation rules.
- **Interaction:** loading, empty, validation, error, success, permissions, and long-content behavior.

Review the plan against the brief. Gradients, card grids, oversized statistics, uppercase labels, and animations are choices, not universal defaults or universal prohibitions. Avoid dressing unrelated products in the same visual formula. Preserve user-specified aesthetics even when they resemble a common pattern.

When a reusable visual contract would help several screens, read [references/design-system.md](references/design-system.md). Create or update a project DESIGN.md only within authorized scope; a one-screen adjustment rarely needs a new design document.

## Build a coherent application

Prefer established components for controls, tabs, tables, dialogs, menus, and forms. Set shared theme tokens before adding per-screen overrides. Avoid CSS selectors that accidentally compete with library styles, and keep custom CSS limited to genuine layout and identity needs.

For a Vue/PrimeVue project, use its existing theme and component APIs, with local or shared tokens as appropriate. For other stacks, follow their established equivalents. This skill does not select Vue globally or require a particular UI dependency.

Reuse page headers, field groups, action placement, status displays, and error presentations where they express the same purpose. Avoid abstracting one-off details into a generic rendering framework. Realistic domain data should drive layout: long names, multiple selections, sparse rows, and large result sets matter more than ideal placeholder cards.

Keep form drafts separate from fetched server data. Make save/cancel behavior explicit, preserve entered values when submission fails, and distinguish an unsaved change from a successful save. Translate server validation into field-level guidance where the API supports it, without changing the backend contract or implying the browser is the authority.

For job tracking, identify the invocation, stage, status, timestamps, and observed counters. Show a percentage only when the server supplies a meaningful total. Keep active-run updates scoped to that invocation and stop polling when appropriate. Distinguish failure from a stage skipped because of dependencies. Sanitize operator errors and do not expose credentials or raw database errors.

Client navigation guards improve the experience; authorization still belongs to the server. Hide unavailable actions while explaining restricted access where useful. Do not turn absent API features into working-looking controls or silently expand backend scope. Clearly label mock data in an authorized prototype.

## Make states and copy useful

- Use visible labels, meaningful grouping, and a clear primary action. Placeholder text does not replace a label.
- Use consistent verbs such as "Save changes", "Create strategy", or "Run pipeline". Match confirmation text to the action that completed.
- Name controls for the user's task rather than internal architecture. An admin stage view may legitimately use technical stage names when they help operators diagnose progress.
- Loading states should preserve context. Empty states should explain the next useful action. Errors should say what failed and how to recover without inventing certainty or exposing internals.
- Status must use text or another cue in addition to color. Respect keyboard focus, semantic structure, reduced motion, and readable contrast. Prefer library accessibility behavior over custom control reimplementations.
- On narrow screens, adapt navigation, form columns, and dense tables deliberately. Keep touch targets usable and preserve access to important table fields through scrolling or a detail view.
- Use motion to communicate a change or guide attention. Avoid decorative animation that interferes with recurring operational work.

## Verify the rendered result

Use browser and screenshot tools when available, discovered through the current tool catalog rather than assumed tool names. Inspect representative wide and narrow layouts, keyboard navigation, long content, and important states. Run the checks appropriate to the change: frontend build/type checks, relevant interaction tests, and repository-required checks.

Compare the implementation with the visual plan and actual user task. Fix clipping, overflow, weak hierarchy, inconsistent spacing, unreadable states, and unclear actions. Remove decoration that does not earn its place. Preserve unrelated edits and avoid changing business rules to simplify a visual implementation.

Report what was built, which visual and behavioral checks actually ran, and any meaningful verification limits. If browser tools or backend fixtures are unavailable, say so; do not claim screenshots, accessibility compliance, or live workflow validation you did not perform. Deploy or publish only within existing authorization.
