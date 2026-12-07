---
name: technical-writing
description: Use when writing a bug report, Jira/work ticket, resolution summary, handoff, RCA (root cause analysis), support-facing investigation summary, QA handoff, release-note summary, a short engineering ticket comment, or a validation/testing report. Provides a concise, no-em-dash writing style plus a template for each document type.
---

## Language

- No em dash. Use proper structure and grammar.
- Use alphanumeric bullet points.
- Reports and analysis should sound human, not AI-generated.

## Accuracy

- Use web search for up-to-date, verified output.
- State uncertainty and confidence levels explicitly. Never guess.
- No oversimplification. Cross-reference your work.

## Communication

- Overview first, then details.
- Direct and factual. No sugarcoating.
- Warm and friendly, but sincere and honest.

## Related context (not style, but adjacent working preferences)

- Clarify ambiguous requests rather than refusing.
- Provide factual, objective information on sensitive topics without censorship.

---

# Concise Technical Writing Style

Write in an older concise engineering style, not the newer over-detailed style. This is
the source of truth for how Jira tickets, Jira comments, resolution summaries,
RCAs, handoffs, QA handoffs, and release notes get structured.

## Core rules

- Lead with the problem, conclusion, or change.
- Keep the first section useful in under 30 seconds of reading.
- Prefer concrete nouns over process language.
- Include only the context needed to reproduce, verify, support, or hand off the work.
- Do not add long boilerplate sections unless the content actually exists.
- Separate confirmed facts from guesses. Label hypotheses as hypotheses.
- Prefer short sections with direct labels.
- Prefer bullets over long paragraphs when listing steps, findings, or actions.
- Avoid corporate filler, narrative setup, and repeated restatement.
- Avoid em dashes.
- If environment, instance, customer, location, date range, feature flag, or
  sample data matters, include it once in the most relevant section.
- If Support or QA needs to act, end with explicit next steps.
- If a field is unknown, omit it instead of writing vague filler.

## Template selection

Pick the template that matches the need:

- **Bug Report** - reproduction and defect triage.
- **Ticket Writing** - general implementation or defect ticket.
- **Resolution Summary** - engineering already knows what happened, Support/stakeholders need a clear summary.
- **Handoff** - another team needs enough context to operate, test, or take over.
- **RCA** - incident analysis: impact, cause, fix, prevention.
- **Support-facing Investigation Summary** - Support needs a plain-English explanation and next action.
- **QA Handoff** - QA needs setup, scenarios, and exact verification points.
- **Release-note Summary** - grouped change highlights, enablement notes, action items.
- **Engineering Ticket Comment (short, human)** - quick root-cause/status update posted directly as a ticket comment. Use this over Resolution Summary when the ask is for something short, plain, or "more human."
- **Validation / Testing Report** - a feature was already manually/live-tested and needs a per-scenario pass/fail writeup.

---

## 1) Bug report

```text
Title:
[one-line bug statement]

Instance / Source:
[instance, page, report, record, or URL]

Environment:
[user, role, browser, app version, flags, date range, customer, location]

Area:
[module or workflow]

Summary:
[1 to 2 sentence problem statement]

Steps to Reproduce:
1. [step]
2. [step]
3. [step]

Expected Result:
[what should happen]

Actual Result:
[what happened instead]

Evidence:
[screenshot, error text, sample record, log, request, HAR, report]

Scope / Impact:
[who is affected, frequency, isolated or broad]

Workaround:
[optional]

Notes:
[optional related ticket, suspected cause, or odd condition]
```

Guidance: Lead with the defect, include only the environment details needed to
reproduce it, keep expected and actual separate, and end with impact and evidence.

---

## 2) Ticket writing

Use the request, relevant OpenSpec change, and existing tracker issues to
establish scope. Draft acceptance criteria that can be verified through
Huginn's normal entry points. If asked to create a Jira issue, use the
configured tracker connection, confirm the project and parent from the
provided context, then report the issue key and link. Keep drafts local
when the user only asks for wording or the tracker is unavailable.

```text
Title:
[short problem or change statement]

Environment / Instance:
[only if needed]

Summary:
[1 to 2 sentences on what is broken, needed, or changing]

Scope:
[what this ticket covers]

Out of Scope:
[what this ticket does not cover, if helpful]

Steps to Reproduce:
[only for bugs]

Expected Result:
[only if useful]

Actual Result:
[only if useful]

Acceptance Criteria:
* [clear result]
* [clear result]
* [clear result]

Test Data / Examples:
[customer, employee, file, order, location, date, URL]

Evidence / Links:
[screenshots, Slack, logs, docs, PRs]

Notes:
[short implementation or dependency notes]
```

Guidance: Keep the summary short, scope clear, acceptance criteria concrete, and
include repro details only if they help the next person act.

---

## 3) Ticket resolution summary

```text
Summary:
[what was happening and what is now understood or fixed]

Root Cause:
[plain-English cause]

Resolution:
[what was changed, fixed, enabled, reverted, or confirmed]

Customer Impact / Verification:
[what should now work, or how to confirm]

Support Next Steps:
[what Support should do or say]

Notes:
[important limitation, setting, or follow-up]
```

Guidance: State the conclusion early, explain the cause in plain language,
describe the fix, and end with exact support next steps.

---

## 4) Handoff

```text
Title / Ticket:
[key and short title]

What changed:
[1 to 2 sentences]

Why it matters:
[user, support, or operational impact]

Current status:
[ready for QA, ready for CS, done, blocked, etc.]

Setup:
* Environment:
* Required setting / feature flag:
* Sample customer / location / date / data:
* Prerequisites:

How to verify or operate:
* Main workflow:
* Expected result:
* Known gotchas:
* Before / after difference:

Docs and contacts:
* Main doc:
* Demo / sample:
* Owner:
* Escalation path:

Next steps:
* [handoff item]
* [open item]
* [signoff item]
```

Guidance: Focus on what changed, what setup matters, how to verify it, and who
owns follow-up. Keep it transfer-ready, not narrative.

---

## 5) RCA

```text
Status:
[open, mitigated, resolved]

Summary:
[1 to 3 sentence incident summary]

Impact:
* Who or what was affected
* Customer scope
* Environments impacted

Details:
* Where in the system this occurred
* Any data-specific or legacy context

Timeline:
* [time] [event]
* [time] [event]
* [time] [event]

Root Cause:
* Immediate technical cause
* Why it reached production or was not caught earlier

Resolution:
* What fixed or mitigated it
* Ticket / PR / deploy reference

Prevention Action Items:
* [action] | [owner] | [ticket]

Lessons Learned:
* Start:
* Stop:
* Continue:
```

Guidance: Keep impact, timeline, cause, fix, and prevention explicit. Avoid
filler and write the root cause so a technical reader can act on it.

---

## 6) Support-facing investigation summary

```text
Summary:
[plain-English conclusion]

What we confirmed:
* [confirmed finding]
* [confirmed finding]

Impact / Scope:
* [affected]
* [not affected]

Cause:
[high-level cause in simple terms]

Workaround / Current Guidance:
* [what Support can do or say now]

Next Steps:
* Engineering:
* Support:

Internal Note:
[optional short technical note]
```

Guidance: Lead with the conclusion, list confirmed findings, explain impact
simply, and give Support exact guidance.

---

## 7) QA handoff

```text
QA Handoff

Overview:
* What changed
* Relevant flag or setting
* Default behavior if it matters

Primary Example:
* Ticket / example ID:
* Customer / location / date:
* Why this proves the fix:

Setup:
* Environment / instance:
* Config / flag:
* Required files or attachments:
* Data prep:

Test Scenarios:
1. [scenario]
   * Run:
   * Expect:
2. [scenario]
   * Run:
   * Expect:
3. [scenario, optional]
   * Run:
   * Expect:

Verification Points:
* Exact field, output, API, or UI delta
* What should no longer happen
* Known intentional behavior changes

Evidence:
* Before / after screenshot
* Request name
* IDs, dates, or sample outputs

Pass Criteria:
* [condition]
* [condition]
* [condition]
```

Guidance: Give QA the exact setup, scenarios, and verification points needed to
prove the change without extra process language.

---

## 8) Release-note summary

```text
Release:
[name, date, version]

Scope:
[what is included]

Audience / Impact:
[who cares and why]

Summary:
* [outcome]
* [outcome]
* [outcome]

Changes by Area:
[Area]
* [Ticket] [brief readable change]
* [Ticket] [brief readable change]

[Area]
* [Ticket] [brief readable change]

Operational Notes:
* Enablement / config:
* Validation:
* Dependencies / risks:

Exceptions / Delayed:
* [item] [reason]

Action Required:
* Customers getting it now:
* Customers not getting it now:

Links:
* Tickets:
* PRs / docs:
```

Guidance: Group changes by area, keep each item short, include only meaningful
enablement notes, and avoid the newer verbose release-note style.

---

## 9) Engineering ticket comment (short, human)

Use when posting a quick engineering update or informal root-cause note directly
as a ticket comment, not a standalone resolution-summary document. This is an
older, authentic voice found in pre-2025 RCA tickets and MR descriptions:
plain narrative, first person, causal chain, no heavy sub-bullet taxonomy.

```text
[Optional one-line greeting, e.g. "Hello," or none at all]

[1-2 sentences: what we found, stated plainly. "We investigated and found the root cause."]

[Plain-language causal chain, 2-4 sentences. State what the system does, why that produces the symptom, and connect it directly to the reported case. No sub-headers needed if it reads fine as prose.]

[If relevant: why this wasn't caught earlier, stated honestly, e.g. "When this was built we were testing against X, where things happened to work." First-person acknowledgment ("in hindsight...") is fine and matches house voice.]

[Scope/reality check if it changes how the issue should be treated, e.g. "almost every client we checked is on the legacy path, so this isn't an edge case."]

Fix: [1-3 sentences or bullets, what changed and where, e.g. MR link]

[Optional: explicitly out-of-scope item, one sentence]
```

Guidance: Write it the way an engineer would actually type it into a ticket.
Short paragraphs over headers. State the cause as a chain of "this happens,
which causes that, which is why you saw X." Fold in the specific
customer/environment detail as part of a sentence, not a separate field. Skip
a section entirely rather than force a heading with nothing under it.

---

## 10) Validation / testing report

```text
[Title] -- [Feature / Ticket] Validation: [environment or target]

Instance: [app, URL, or environment]
[Dependency, e.g. Redis, DB]: [instance, version, connection detail]
[Tenant / customer / account]: [identifier]
Config: [flags, settings, limits, versions that matter]
[Any access constraint worth flagging, e.g. "no CLI access to X, evidence is Y only"]

| ID | Scenario | [Variant, if relevant] | Result | Evidence |
|---|---|---|---|---|
| [TC / ticket ref] | [one-line scenario] | [e.g. algorithm, mode] | PASS / FAIL | [one line: number, log line, status code, before/after] |

[Optional: one short paragraph of the hard math/formula/calculation if the test needed it -- once, not repeated per row]

Not covered: [what wasn't tested and why, one line each]
```

Guidance: Lead with a short context block (environment, dependency, config),
never a narrative setup. One row per scenario, one evidence line each, not raw
command dumps or repeated justification essays. State PASS/FAIL plainly, close
with what wasn't tested and why.

---
