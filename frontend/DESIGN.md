# Huginn workspace design

## Foundation

Use the MIT PrimeVue 4 Aura preset with a dark green primary action. The application
tokens in `src/shared/theme/tokens.css` define Geist typography (Studio's `--font-sans`), 16px body,
14px helper/status text, 24px page titles, 1.5 line height, a 4px spacing rhythm,
8px radii and a 1120px main column. The sign-in card is at most 400px wide.
Surfaces are white with restrained borders. Status always includes text.

## Primitives (transition to Studio)

ADR-0020 moves the UI to shadcn-vue (Reka UI, Nova style), Tailwind CSS v4 and
Hugeicons with the Design Studio look. Until every screen moves across and PrimeVue
is removed, both systems coexist:

1. New UI uses the primitives in `src/shared/ui/primitives` (button, input, label,
   dropdown-menu, dialog, sheet, tabs, tooltip, avatar) and Hugeicons from
   `@hugeicons/core-free-icons` through `HugeiconsIcon`. Add more with
   `npx shadcn-vue@latest add <name>`, then match the classes to the Studio kit.
   Generated files that forward props to Reka fail `exactOptionalPropertyTypes`; mark
   that one element with the same `@vue-expect-error` comment the others use.
2. Studio tokens live in `src/shared/theme/studio-theme.css` (verbatim); the Tailwind
   entry is `src/shared/theme/ui.css`. Dark mode is the `dark` class on `<html>`.
3. Tailwind generates utilities only for the `@source` folders listed in `ui.css`.
   Add a folder there before using utility classes in it.
4. There is no global preflight; the reset applies to `[data-slot]` elements only,
   and `tokens.css` leaves their type and focus styles alone.
5. `tokens.css` is unlayered, so its rules outrank Tailwind utilities on primitives
   regardless of specificity (for example the form rules setting `min-width: 0` and
   `max-width: 100%` on inputs). A primitive that needs a different value inside such
   a form must override it in plain CSS until UI foundation 4 moves `tokens.css` into a
   layer.
6. The user menu's Dark mode item is disabled with "Coming soon" until UI foundation 4,
   gated on `src/shared/availability/colorModeSwitch.ts`. Flipping that constant turns on
   `src/shared/theme/colorMode.ts`: a stored choice, else the system preference, applied
   as the `dark` class. The label names the mode a click switches to.
7. `npm run dev` serves `/ui-preview.html`, a dev-only page showing every primitive
   in light and dark mode. It is not part of the production build.

## Shell

1. The top navigation holds the brand, Matches, Profile and the user menu. Matches is
   home. Pages that the navigation already names keep their h1 for screen readers only.
2. The top bar shows the current page's title and breadcrumbs from route metadata.
   `PageHeader` publishes the title through the key in `src/shared/navigation/pageTitle.ts`.
3. Settings is a modal, not a page, and the user menu's one Settings item is its entry
   point. The menu shows the avatar, name and email, then Settings, Dark mode and Sign out. Settings
   opens at Account; a page can open it at a section (Account, Security and, for
   administrators, Admin) through `openSettingsKey`. Its
   body scrolls inside the modal, and it asks before discarding unsaved changes. Admin
   tools are full pages that open behind it.
4. An unverified account sees a banner under the navigation on every page, since
   verification gates weekly recommendations. Its Open Security button opens Settings at
   Security.

## Matches

1. Matches are a grid of tiles; the whole tile opens the match detail page.
2. Search filters the current page only, and its empty message says so. Pagination sits
   outside the grid and empty states, so Next and Previous remain when a search finds
   nothing on this page.

## Profile

1. Profile reads as a page, not a form: a business card (name, title or tagline, initials
   avatar, business name and location), then Services, then the ICP as tags. No input is
   visible at rest, and the account email lives in Settings only.
2. Each section is one click target that opens a dialog for that section only. Hover and
   keyboard focus reveal an Edit affordance; touch screens show it always.
3. The card saves the person through `PATCH /me` and the business through
   `PATCH /me/business`. Services and ICP share one fixed-size dialog over the business
   setup `PUT`, in three steps: Services, Clients (industries, company sizes, countries)
   and Exclusions (industries, countries, companies). Each step is a heading, one line of
   description and its inputs, with no extra labels or help text. The dialog does not ask
   for an ICP name; a new ICP is saved as "Ideal clients". Services opens it on step 1,
   Ideal clients on step 2; all steps share one draft. Until a business name, service and
   ICP all exist, each step leads on to the next, and Save returns to whichever step is
   incomplete ("Set up matching").
4. A section whose load fails shows ErrorState with a retry, never its empty placeholder.
5. A dialog asks before discarding changes, including on Escape and route changes. Escape
   while a select has focus is left to the select (PrimeVue marks it handled), so it
   never closes the dialog; Escape anywhere else in the dialog, header included, does.

## Disabled until backend

UI without a backend stays visible but disabled rather than pretending to work.

1. Controls are native disabled buttons with `title="Coming soon"`, gated on the single
   constant in `src/shared/availability/awaitingBackend.ts`.
2. This covers match thumbs up and down.
3. Copy with no data states what is true ("Client list is coming soon."), not a promise
   the user can act on. ICP annotations are hidden while empty.
4. These features hold in-memory state only. Nothing about them is written to
   `localStorage` or any other store, and file upload is not offered.

## Accessibility and states

Every page has one h1. Navigation changes focus to that heading; the shell's
skip link reaches main content. Visible focus rings, visible form labels,
credential autocomplete, native paste and keyboard controls
support authentication. Pending buttons prevent duplicate submission. Errors
use alert feedback. Sign-in failure preserves the email and clears the password.

Use PageHeader, FieldFeedback, LoadingState, EmptyState, ErrorState and StatusLabel
for shared states. `useDirtyDraft` keeps background refresh separate from edits,
asks before discarding changes, and warns on browser departure only while dirty.
Query data is cleared when identity or session proof changes. A 403 retains
identity and drafts and asks for reload; mutations are never automatically replayed.

The accessibility target is WCAG 2.2 AA. Playwright/axe covers representative
login, error and workspace states, 320px reflow, keyboard focus and reduced motion.
Automated scans supplement manual inspection; they do not establish conformance.
Recorded verification and screenshot inspection belong in the implementation log.
