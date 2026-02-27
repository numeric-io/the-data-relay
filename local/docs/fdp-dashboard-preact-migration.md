---
type: doc
description: Design doc for migrating the FDP dashboard from vanilla JS to Preact + htm via CDN ESM imports — component tree, state design, hook patterns, migration checklist.
tags:
  - inbox
  - data-platform
project: fdp
created_at: 2026-02-10
---

# FDP Dashboard: Preact + htm Migration

## Context

The FDP dashboard (`dashboard.js`) has grown to ~430 lines of vanilla JS with a custom `html` tagged template engine for string-based rendering. The template engine has non-obvious semantics — `html.raw()` / `html.each()` return `{ __raw }` wrapper objects that are only valid inside `html` tagged templates, not as standalone return values. This caused `[object Object]` rendering bugs on first use.

The dashboard also manages card state, countdown timers, action execution with async status polling, and card collapse/expand — all via global state and direct DOM manipulation (`innerHTML`, `getElementById`, `querySelector`, `classList`).

**Decision:** Migrate to [Preact](https://preactjs.com/) + [htm](https://github.com/developit/htm) loaded via CDN [ESM imports](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Modules). This gives us a real component model with hooks, automatic escaping via vDOM, and proper lifecycle management — with no build step, no npm packages, and no bundler.

**Why not React?** React would require a build step and bundler config. The dashboard is a dev-only tool — the overhead isn't justified. Preact is ~3KB and API-compatible.

**Why not stay vanilla?** The custom template engine is a growing liability. We're reinventing (poorly) what a component model gives us for free. The wrapper semantics are a footgun, and the global state / direct DOM manipulation pattern doesn't scale.

## Files

| File | Change |
|------|--------|
| `workspaces/backend/src/fdp/static/dashboard.js` | Complete rewrite |
| `workspaces/backend/src/fdp/static/dashboard-shell.html` | Add importmap, remove refresh bar, `type="module"` on script tag |
| `workspaces/backend/src/fdp/static/dashboard.css` | No changes |
| `workspaces/backend/src/fdp/routes.ts` | No changes |

## HTML Shell Changes

1. Add [importmap](https://developer.mozilla.org/en-US/docs/Web/HTML/Element/script/type/importmap) in `<head>` pinning exact CDN versions:
   ```html
   <script type="importmap">
   {
     "imports": {
       "preact": "https://esm.sh/preact@10.25.4",
       "preact/hooks": "https://esm.sh/preact@10.25.4/hooks",
       "htm/preact": "https://esm.sh/htm@3.1.1/preact"
     }
   }
   </script>
   ```
2. Remove the `<div class="refresh-bar">...</div>` block — moves into the Preact `RefreshBar` component (because `refreshAll` needs component state access).
3. Change `<script src=...>` to `<script type="module" src=...>`.

Static content (title, image, `dashboard-root` div) stays in HTML.

## Component Tree

```mermaid
graph TD
    App --> RefreshBar
    App --> DG["DomainGroup[]"]
    DG --> SC["SubsystemCard[]"]
    SC --> CH[CardHeader]
    CH --> AB["ActionButton[]"]
    SC --> AS["ActionStatus?"]
    SC --> CB[CardBody]
    CB --> S["Section[]"]
    S --> SG[StatGrid]
    S --> TS[TableSection]
    S --> SL[StatusListSection]
    S --> KV[KVSection]
    S --> HS["HTMLSection<br>(dangerouslySetInnerHTML)"]
    S --> GH[GroupHeaderSection]
    S --> BS["BannerSection<br>(dangerouslySetInnerHTML)"]
```

## State Design

### App

Owns two pieces of state:
- **`manifest`** — fetched once on mount from `GET /fdp/api/manifest`. Array of subsystem definitions.
- **`refreshKey`** — integer, incremented by "Refresh All" button. Passed as a prop to every `SubsystemCard`. When it changes, all cards refetch and reset their countdowns.

### SubsystemCard

Self-contained. Each card owns:

| State | Type | Purpose |
|-------|------|---------|
| `sections` | `array \| null` | Fetched panel data (null = loading) |
| `error` | `string \| null` | Fetch error message |
| `collapsed` | `boolean` | Card collapse/expand |
| `countdown` | `number` | Seconds until next auto-refresh (displayed) |
| `pollingStatus` | `{ state, message } \| null` | Async action polling indicator |
| `countdownRef` | `ref` | Source of truth for countdown inside interval callback |

Each card runs its own 1s `setInterval` via `useEffect` with cleanup. No global timer. Cards refetch and reset countdown when `refreshKey` changes (via `useEffect` dependency).

**Timer pattern — ref + state:**
- `countdownRef` is the source of truth inside the interval callback (avoids stale closures).
- `countdown` state is set from it each tick, driving the display re-render.

### ActionButton

Extracted to keep SubsystemCard under 70 lines. Owns button label/disabled/error-class state. Handles:
- Action execution POST to `/fdp/api/subsystems/{id}/actions/{actionID}`
- Async polling via `setInterval` with a **200-poll cap** (~10 min at 3s intervals)
- Communicates polling status up to SubsystemCard via `onPollingStatus` callback

Polling interval ID stored in a ref, cleared on unmount via cleanup `useEffect`.

## dashboard.js Structure

Top to bottom:

1. **Imports** — `preact`, `preact/hooks`, `htm/preact`
2. **Constants** — `DOMAIN_ORDER`, `DOMAIN_LABELS`
3. **Utilities** — `relTime()`, `isTimestamp()`, `formatCell()` (carried over as-is)
4. **Section components** — 7 components + `Section` dispatcher
5. **ActionButton** — action execution + status polling
6. **SubsystemCard** — fetch lifecycle, timer, collapse, action status
7. **RefreshBar** — static links + refresh button
8. **App** — manifest fetch, domain grouping, refreshKey state
9. **Mount** — `render(html\`<${App} />\`, document.getElementById('dashboard-root'))`

## What Gets Deleted

- `esc()` — vDOM handles escaping automatically
- `html()` tagged template + `html.raw()` + `html.each()` — replaced by htm's `html`
- All `innerHTML` assignments — replaced by component rendering
- All `getElementById` / `querySelector` calls — replaced by component state + refs
- All inline `onclick` string handlers — replaced by `onClick` props with closures
- Global `timers` object — each card owns its interval via `useEffect`

## What Carries Over

- `relTime(ts)` — pure function, unchanged
- `isTimestamp(value)` — pure function, unchanged
- `formatCell(value)` — pure function, returns string (no longer needs escaping since vDOM handles text content)
- All CSS class names — unchanged, CSS file untouched
- All API endpoint URLs and request/response shapes — unchanged

## Key Patterns

**dangerouslySetInnerHTML** for `HTMLSection` and `BannerSection` (trusted server HTML):
```js
html`<div dangerouslySetInnerHTML=${{ __html: section.html }} />`
```

**refreshAll via prop** — App increments `refreshKey`, cards react via `useEffect([refreshKey])`.

**Timer with ref** — `countdownRef` avoids stale closures in the interval callback. State is set from ref each tick.

**Polling cleanup** — Interval ID in a ref, cleared in cleanup `useEffect`. Max 200 polls (10 min cap).

**`class` not `className`** — htm with Preact accepts `class` (HTML attribute name), not `className`. All existing class strings work as-is.

**`onClick` not `onclick`** — Event handlers in htm/Preact use camelCase. No more inline onclick string attributes.

## Caveats

**CDN dependency:** Dashboard won't load without internet. Acceptable for a dev tool. If offline matters in the future, vendor the bundles into `static/` and serve from `/fdp/assets/`.

**No `@numeric-io/ui`:** Preact is not React — the component library won't work here without [preact/compat](https://preactjs.com/guide/v10/switching-to-preact/). Out of scope for this migration; the dashboard uses its own CSS.

## Verification

1. Load the dashboard at the local URL
2. All subsystem cards render with correct sections (all 7 kinds)
3. Per-card countdown timers tick independently, refetch at 0
4. "Refresh All" resets all countdowns and refetches all cards
5. Per-card refresh button works
6. Card collapse/expand works (arrow rotates, body hides)
7. Action buttons: fire-and-forget shows message, restores after 3s
8. Action buttons: async actions show polling indicator with running/completed/failed states
9. No `[object Object]` anywhere
10. No console errors
11. CSS renders identically — no visual regressions

## Related

- [[lakehouse-s3-data-exchange]] — systems doc for the S3 data exchange feature (another FDP subsystem displayed on this dashboard)
