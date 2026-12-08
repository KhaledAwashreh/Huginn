# 0020: shadcn-vue, Tailwind CSS v4 and Hugeicons for the browser UI

Status: Accepted
Date: 2026-12-06
Deciders: Craig Phillips, Khaled Awashreh

## Context and Problem Statement

ADR-0016 chose MIT PrimeVue 4 (Aura preset) as the browser component library.
The product now targets the Design Studio look: neutral greys, hairline rings
instead of borders and shadows, 32px controls, Geist type and Hugeicons.
Restyling PrimeVue toward that look means fighting a preset, a token system and
component markup Huginn does not own. Someone reading the frontend during the
transition will see two component systems side by side; this ADR records why,
and that the coexistence is temporary.

## Decision Drivers

1. Full control over component markup and classes, so the Studio look can be
   matched exactly rather than approximated through preset overrides.
2. Stay on Vue: the look is portable, and ADR-0016's Vue, Router and TanStack
   Vue Query choices are unaffected.
3. The app is small (PrimeVue in about 60 files, mostly Button and InputText),
   so one dedicated migration pass is affordable.
4. Existing screens must keep working unchanged until that pass.

## Considered Options

1. shadcn-vue (Reka UI) with Tailwind CSS v4 and Hugeicons, copied into the
   repository (chosen).
2. Keep PrimeVue and restyle it with a custom preset or unstyled mode plus
   pass-through classes.
3. Switch to React to use the Design Studio component files directly.

## Decision Outcome

Chosen option: 1, shadcn-vue with Tailwind CSS v4 and Hugeicons. Its
components are source code Huginn owns, so the Studio classes apply directly,
and Reka UI supplies the accessible behaviour PrimeVue supplied before.

This supersedes ADR-0016's choice of PrimeVue only. The rest of ADR-0016 (Vue
SPA, session bootstrap, pinned toolchain, generated transport types) stands.

1. Tailwind CSS v4 is configured in CSS through `@tailwindcss/vite`, with no
   `tailwind.config.js`.
2. Studio's `theme.css` replaces the shadcn-vue default theme variables. Light
   and dark modes follow a `dark` class on `<html>`.
3. Hugeicons (free set) replaces Lucide as screens move across.
4. Until the migration pass, Tailwind's global preflight stays off so it cannot
   restyle PrimeVue screens. The new primitives get a reset scoped to their own
   elements instead.
5. The migration of every screen and the removal of PrimeVue, `@primeuix/themes`
   and Lucide happen in one later pass ("UI foundation 4").

### Consequences

1. Good: Component markup and styles are local source, so the look is
   adjustable without overriding a third-party preset.
2. Good: New screens (user menu, settings, profile dialogs, match drawer) can be
   built on the target primitives straight away.
3. Bad: Two component systems and two icon sets coexist until the migration
   pass, which adds bundle weight and a rule about which one new code uses.
4. Bad: Owned component source means upstream fixes arrive only when someone
   re-runs `shadcn-vue add` or copies them in.

## Pros and Cons of the Options

### shadcn-vue with Tailwind CSS v4 and Hugeicons

1. Good: Same component model and class recipes as the Design Studio source.
2. Good: Reka UI covers focus management, dismissal and ARIA for menus, dialogs,
   sheets, tabs and tooltips.
3. Bad: Adds Tailwind and a CSS layering concern while PrimeVue is still present.

### Restyle PrimeVue

1. Good: No migration of existing screens.
2. Bad: Matching the Studio rings, radii and density means overriding much of
   the Aura preset, and component markup stays outside Huginn's control.

### Switch to React

1. Good: The Design Studio files could be used unchanged.
2. Bad: Rewrites the whole frontend for a look that ports to Vue.

## Related

1. [ADR-0016](0016-browser-foundation-and-session-bootstrap.md), superseded in
   its component library choice only.
2. Notion Tasks: "UI foundation 1: Tailwind v4 upgrade (no visual changes)",
   which carries the Studio UI spec and kit, and "UI foundation 4: Migrate all
   screens to shadcn-vue and remove PrimeVue".
3. Design Studio by Pat Morgan, MIT licence:
   https://github.com/itspatmorgan/design-studio.
4. `frontend/DESIGN.md`.
