---
type: doc
description: Lightweight framework for FDP subsystem registration — dashboard, seeding, and teardown capabilities.
tags:
  - inbox
project: fdp
created_at: 2026-02-08
---

# Omega Subsystem Framework (OSF)

## Problem

The system dashboard is a monolithic `dashboard.html` backed by ad-hoc API routes in `dev-router.ts`. Adding visibility into a new subsystem requires editing both files. Every subsystem's data-fetching and rendering logic is tangled into one place, owned by nobody. There is no standard way to seed dev data or tear down individual subsystems.

The dashboard itself is useful beyond local development. Internal users would benefit from system visibility in production. A custom dashboard can be made as readable as we desire for non-technical staff. Note, though, that seeding and teardown are inherently destructive and must never be reachable outside local dev.

## Proposal

A lightweight framework where each subsystem publishes an `FDPSubsystem` — a single registration that declares up to four capabilities:

1. **Dashboard** — what to show on the system dashboard (structured data + render spec). Available in all environments, restricted to internal users in production.
1. **Seed** — how to populate this subsystem with dev/test data from shared fixtures. Local only.
1. **Teardown** — how to cleanly remove this subsystem's data without disturbing others. Local only.
1. **Actions** — subsystem-specific operations triggered from the dashboard UI (e.g., "trigger source data sync", "retry failed items"). Local only.

A central registry collects subsystems, generates API routes, and renders the dashboard.

```mermaid
flowchart TB
    subgraph capabilities["FDPSubsystem Capabilities"]
        direction LR
        DASH["Dashboard<br>fetchData + renderSpec"]
        SEED["Seed<br>coupled + upstream deps"]
        TEAR["Teardown<br>per-subsystem cleanup"]
        ACT["Actions<br>trigger operations"]
    end

    S1["src/canonical/<br>fdp-subsystem.ts"] & S2["src/data-lake/<br>fdp-subsystem.ts"] & S3["src/billing/<br>fdp-subsystem.ts"] -->|declare| capabilities

    capabilities -->|register| REG["FDPRegistry"]

    REG -->|mounts| ALL_ENV
    REG -->|mounts| LOCAL

    subgraph ALL_ENV["All Environments — internal users only"]
        M["GET /fdp/api/manifest"]
        D["GET /fdp/api/subsystems/:id"]
        SH["GET /fdp/dashboard"]
    end

    subgraph LOCAL["Local Dev Only"]
        AR["POST .../actions/:actionId"]
        SR["POST /fdp/api/seed"]
        TR["POST /fdp/api/teardown"]
    end

    ALL_ENV & LOCAL --> SHELL["Dashboard Shell<br>vanilla HTML/JS — no build step"]

    SHELL -->|renders| CARDS["Subsystem Cards<br>stat-grid · table · status-list<br>kv · banner · group-header"]
```

## FDPSubsystem Interface

```typescript
interface FDPSubsystem {
  id: string                          // "canonical-queue"
  title: string                       // "Canonical Queue"
  domain: 'global' | 'lakehouse' | 'core'
  type: 'ingestion' | 'transformation' | 'processing' | 'storage' | 'health'

  dashboard: DashboardSpec
  seeding?: SeedSpec                   // local-only capability
  actions?: ActionSpec[]               // local-only capability
}

interface DashboardSpec<T = unknown> {
  layout: 'half' | 'full'             // grid placement hint
  refresh_interval_s: number           // per-subsystem refresh rate

  fetchData(ctx: FDPContext): Promise<T>
  renderSpec(data: T): PanelContent
}

interface SeedSpec {
  // Coupled dependencies: subsystems whose lifecycle is bound to this one.
  // If this subsystem is torn down, coupled subsystems must also be torn down.
  // Example: tearing down source data must also teardown the ATP subsystem
  // running sqlmesh against it.
  coupled: string[]

  // Pipeline dependencies: upstream subsystems through which data flows on
  // its way to this subsystem. When seeding, only the furthest-downstream
  // subsystem in a pipeline path needs to be seeded — upstream fixtures are
  // skipped. Example: seeding canonical tables skips raw source data.
  upstream: string[]

  seed(ctx: FDPContext, data: SeedData): Promise<SeedResult>
  teardown(ctx: FDPContext): Promise<TeardownResult>
}

interface ActionSpec {
  id: string                           // "trigger-sync", "retry-failed"
  label: string                        // "Trigger Sync", "Retry Failed Items"
  variant: 'default' | 'danger'
  confirm?: string                     // if set, shell shows a confirmation dialog before firing

  execute(ctx: FDPContext): Promise<Result<{ message: string; track?: string }>>
  checkStatus?(ctx: FDPContext, track: string): Promise<ActionStatus>
}

type ActionStatus =
  | { state: 'running';   detail?: string }
  | { state: 'completed'; message: string }
  | { state: 'failed';    message: string }

interface FDPContext {
  log: Observability
  tenant_id: string
  databases: Databases
  lakehouseDiagnostics: ILakehouseDiagnosticsReader  // read-only query interface
}

type SeedResult = { records_written: number }
type TeardownResult = { records_deleted: number }
```

Dashboard is required. Seeding, teardown, and actions are optional — some subsystems (like service health) are read-only and have nothing to seed or act on.

`DashboardSpec<T>` is generic over the data type flowing between `fetchData` and `renderSpec`. In practice, subsystems use a `defineDashboard()` factory to get type inference without annotating `T` explicitly.

## Render Primitives

Subsystems return a declarative spec. The dashboard shell owns all rendering.

```typescript
type PanelContent = { sections: PanelSection[] }

type PanelSection =
  | { kind: 'stat-grid'; items: { label: string; value: string | number; color?: string }[] }
  | { kind: 'table'; columns: string[]; rows: Record<string, string | number>[] }
  | { kind: 'status-list'; items: { label: string; status: 'ok' | 'warn' | 'error' | 'unknown'; detail?: string }[] }
  | { kind: 'kv'; pairs: { key: string; value: string | number }[] }
  | { kind: 'html'; html: string }            // escape hatch — rendered raw, must be trusted server-side content
  | { kind: 'group-header'; label: string; badges?: { text: string; variant: 'ok' | 'neutral' }[]; detail?: string }
  | { kind: 'banner'; variant: 'warning' | 'info'; html: string }  // rendered raw, must be trusted server-side content
```

This covers seven rendering patterns: stat counters, data tables, service health dots, key-value pairs, raw HTML (escape hatch), section group headers, and alert banners.

### Existing Subsystem Breakdown



TODO: Figure out the right subsystem cuts

## Registration

Subsystems are co-located with the code they describe and explicitly imported into a central registry.

```
src/canonical/fdp-subsystem.ts                   → canonical queue
src/data-lake/data-ingestion/fdp-subsystem.ts    → data inngestion
src/billing/svc/lakehouse-sync/fdp-subsystem.ts  → lakehouse sync
...
```

```typescript
// src/fdp/registry.ts
import { canonicalQueue } from '~/canonical/fdp-subsystem'
import { dataInngestion } from '~/data-lake/data-ingestion/fdp-subsystem'
// ...

const registry = new FDPRegistry()
registry.register(canonicalQueue)
registry.register(dataInngestion)
```

## Auto-Generated Routes

The registry generates three sets of routes with different access controls:

### Dashboard routes (all environments, internal users only)

```
GET  /fdp/api/manifest                → { subsystems: [{ id, title, domain, type, layout, refresh_interval_s, has_seed, actions? }] }
GET  /fdp/api/subsystems/:id          → result of subsystem.dashboard.fetchData() + renderSpec()
GET  /fdp/dashboard                   → dashboard shell HTML
```

### Action routes (local only)

```
POST /fdp/api/subsystems/:id/actions/:actionId         → Result<{ message, track? }>
POST /fdp/api/subsystems/:id/actions/:actionId/status  → ActionStatus (polling)
```

The registry looks up the subsystem, finds the action by ID, calls `execute()`, and returns the result. If the result includes a `track` token, the shell begins polling the status endpoint. The shell re-fetches subsystem data after a successful action so the panel reflects the new state.

### Seed/teardown routes (local only)

```
POST /fdp/api/seed                    → { scenario: "base", subsystems: ["lakehouse-sync"] }
POST /fdp/api/teardown                → { subsystems: ["lakehouse-sync"] }
```

## Dashboard Shell

A single HTML page (replacing `dashboard.html`) that:

1. Fetches `/fdp/api/manifest` to discover subsystems.
1. Renders a grid of cards grouped by domain, with type indicated via badge/icon.
1. For each subsystem, fetches its data endpoint and renders the spec using a shared renderer that maps each `PanelSection` kind to HTML.
1. Manages per-subsystem refresh timers based on `refresh_interval_s`.
1. In local dev: renders "Seed" and "Teardown" buttons on subsystems that support them, plus global "Seed All" / "Teardown All" controls. The manifest includes `has_seed` so the shell knows which controls to render, and the shell hides these controls entirely when the seed/teardown endpoints are absent (i.e. in production).
1. In local dev: renders action buttons in the card header for subsystems that declare actions. If the action has a `confirm` message, the shell shows a confirmation dialog before firing. After execution, the result message is displayed and the panel data is re-fetched.

The renderer is ~100 lines of vanilla JS. No build step, no framework.

## Actions

Actions are subsystem-specific operations that can be triggered from the dashboard UI. They are scoped to local development only — the manifest omits action metadata in production, and the action routes are never mounted outside local dev.

### Declaration

A subsystem declares actions as an optional array on the `FDPSubsystem` interface. Each action has an `id`, a human-readable `label`, a `variant` controlling button styling (`default` or `danger`), and an optional `confirm` string that gates execution behind a confirmation dialog.

```typescript
export const dataInngestionSubsystem: FDPSubsystem = {
  id: 'data-inngestion',
  title: 'Data Inngestion',
  // ...
  actions: [
    {
      id: 'trigger-el-sync',
      label: 'Trigger EL Sync',
      variant: 'default',
      async execute(ctx) {
        assert(GlobalEnv.get().IS_LOCAL, 'action called outside local dev')
        await dataLakeInngest.send([{
          name: DataLakehouseEventKey.EltTriggered,
          data: { meta: { tenantID: ctx.tenant_id }, data: {} },
        }])
        return Results.ok({ message: `EL sync triggered for tenant ${ctx.tenant_id}` })
      },
    },
  ],
}
```

### Manifest

The manifest includes action metadata only when running locally. In production, the `actions` field is omitted entirely — the shell never sees it, and there are no action buttons to render.

```typescript
// In getManifest(), only include actions when IS_LOCAL is true.
{
  id: s.id,
  title: s.title,
  // ...
  actions: isLocal
    ? s.actions?.map(a => ({ id: a.id, label: a.label, variant: a.variant, confirm: a.confirm }))
    : undefined,
}
```

### Shell Rendering

Action buttons render in the card header, next to the existing refresh button. The shell reads the `actions` array from the manifest entry and renders a button per action. On click:

1. If the action has a `confirm` message, show a confirmation dialog. Abort if cancelled.
1. POST to `/fdp/api/subsystems/:id/actions/:actionId`.
1. Display the result message (inline or as a toast).
1. If the result includes a `track` token, begin polling for completion status (see Async Action Tracking below).
1. Re-fetch the subsystem data and reset the refresh timer.

### Access Control

Actions follow the same paired-assertion pattern as seeding:

**1. Route-level:** The action route is only mounted when `IS_LOCAL`. No code path can reach it in production.

**2. Manifest-level:** Action metadata is stripped from the manifest in production. The shell never sees actions, so no buttons are rendered.

**3. Handler-level:** Each `execute()` function asserts the environment before running.

```typescript
async execute(ctx: FDPContext) {
  assert(GlobalEnv.get().IS_LOCAL, 'action called outside local dev');
  // ...
}
```

Three independent checks: the route doesn't exist, the manifest doesn't advertise it, and the handler refuses to run.

### Async Action Tracking

Some actions kick off async work (e.g., triggering an Inngest event) where it's useful to know when the downstream work completes. The framework supports this via an opt-in tracking protocol.

#### How it works

1. `execute()` returns `Result<{ message: string; track?: string }>`. The `track` field is an opaque token — for Inngest actions, this is the event ID returned by `inngest.send()`.
2. If the action also implements `checkStatus(ctx, track)`, the framework exposes a status-polling endpoint.
3. The shell sees the `track` token in the execute response, renders a persistent status toast on the card ("EL Sync running..."), and polls the status endpoint every few seconds.
4. When `checkStatus` returns `completed` or `failed`, the toast resolves and the panel data is re-fetched.

```mermaid
sequenceDiagram
    participant Shell
    participant OSF as OSF Route
    participant Action
    participant Inngest

    Shell->>OSF: POST /actions/trigger-el-sync
    OSF->>Action: execute(ctx)
    Action->>Inngest: inngest.send(event)
    Inngest-->>Action: eventID
    Action-->>OSF: Result.ok({ message, track: eventID })
    OSF-->>Shell: { ok: true, data: { message, track } }

    loop Poll until resolved
        Shell->>OSF: POST /actions/trigger-el-sync/status { track }
        OSF->>Action: checkStatus(ctx, track)
        Action->>Inngest: GET /v1/events/{eventID}/runs
        Inngest-->>Action: run status
        Action-->>OSF: ActionStatus
        OSF-->>Shell: { state: 'running' | 'completed' | 'failed' }
    end

    Shell->>OSF: GET /subsystems/data-inngestion (re-fetch panel)
```

#### ActionStatus

```typescript
type ActionStatus =
  | { state: 'running';   detail?: string }
  | { state: 'completed'; message: string }
  | { state: 'failed';    message: string }
```

#### Route

```
POST /fdp/api/subsystems/:id/actions/:actionId/status  { track: "..." }
```

Calls `action.checkStatus(ctx, track)` if defined. Returns 404 if the action doesn't support tracking.

#### Opt-in per action

Actions without `checkStatus` work exactly as before — fire and forget. Only actions that return a `track` token and implement `checkStatus` get the polling behavior. This keeps simple actions simple.

### Inngest API Client

Async action tracking requires querying the Inngest REST API to resolve event IDs into function run statuses. Rather than ad-hoc `fetch` calls, this is encapsulated in an `InngestAPIClient` class.

The codebase already has loose `getRun(runId)` and `cancelRun(runId)` functions in `src/inngest/index.ts` that manually construct URLs and auth headers. These move into the client class, along with the new `getRunsForEvent` capability needed for action tracking.

```typescript
class InngestAPIClient {
  constructor(private signingKey: string, private baseURL: string)

  // Run lifecycle — existing capabilities, currently loose functions.
  getRun(runID: string): Promise<Result<RunInfo>>
  cancelRun(runID: string): Promise<Result<void>>

  // Event-to-run resolution — new capability for action tracking.
  // Calls GET /v1/events/{eventId}/runs.
  getRunsForEvent(eventID: string): Promise<Result<RunInfo[]>>

  // Convenience method for action checkStatus implementations.
  // Resolves an event ID to an ActionStatus by checking all associated runs.
  checkEventCompletion(eventID: string): Promise<ActionStatus>
}
```

The client handles:
- **Base URL selection:** `http://localhost:8288` for local dev, `https://api.inngest.com` for production.
- **Auth headers:** Bearer token from signing key in production, empty locally.
- **Environment header:** `x-inngest-env: Production` in prod, empty locally.

A subsystem action's `checkStatus` implementation then becomes a one-liner:

```typescript
async checkStatus(_ctx, track) {
  return inngestAPI.checkEventCompletion(track)
}
```

### Future: Parameterized Actions

The initial implementation supports panel-level actions with no parameters. A future extension could support row-level actions where the shell passes context (e.g., which row was clicked) back to the handler:

```typescript
interface ActionSpec {
  id: string
  label: string
  scope: 'panel' | 'row'       // 'row' means the shell passes the clicked row's data
  // ...
  execute(ctx: FDPContext, params?: unknown): Promise<ActionResult>
}
```

This is not in scope for the initial implementation.

## Seeding

### Dependency Declaration

As part of its seeding config, an OSF subsystem declares two sets of dependencies:

1. **Coupled dependencies** (`coupled`) — subsystems whose lifecycle is bound to this one. If this subsystem is torn down, its coupled dependencies must also be torn down (and vice versa). This enforces strong invariants about systems that cannot exist independently. E.g., tearing down source data must also teardown the ATP subsystem running sqlmesh against it, because sqlmesh models reference the source tables.

1. **Pipeline dependencies** (`upstream`) — subsystems upstream in the data flow. These are soft: when seeding, only the furthest-downstream subsystem in a given pipeline path needs to be seeded. Upstream fixtures are skipped because the downstream seed already contains the data in its transformed form. E.g., if we seed the canonical tables directly, we do not need or want to also seed the raw source data tables.

If a subsystem appears in both `coupled` and `upstream`, the coupled relationship takes precedence — the subsystem is treated as lifecycle-bound, not skippable.

### Shared Seed Data

```
src/dev/seed-data/
  scenarios/
    base/                         # default scenario
      data-inngestion.json        # raw source records
      canonical-queue.json        # canonical objects
      lakehouse-sync.json         # ClickHouse rows
    high-volume/                  # alternative scenario
      ...
```

Scenarios are named directories of fixture files. The orchestrator loads the scenario, then passes each subsystem its fixture file (if present). A subsystem with no fixture file in the active scenario is skipped.

## Teardown

Every seedable subsystem must implement `teardown()`. This deletes the data owned by that subsystem — and only that subsystem. The purpose is fast dev-loop iteration: tear down a subsystem, re-seed it, and see fresh results without nuking the whole pipeline.

Teardown is independent of pipeline dependencies. You can tear down a single mid-pipeline subsystem without touching upstream or downstream. The subsystem knows what tables/rows it owns and is responsible for cleaning only those. However, coupled dependencies are enforced: tearing down a subsystem also tears down its coupled dependents.

Teardown All runs in **reverse** dependency order (downstream first) so that foreign key constraints and watermark references are cleaned up before their sources disappear.

```
Request: teardown(["lakehouse-sync", "canonical-queue"])
→ reverse topo-sort: lakehouse-sync → canonical-queue

Request: teardown(["canonical-queue"])
→ just canonical-queue, immediately
```

## Access Control

The dashboard, actions, and seed/teardown capabilities have different access profiles.

### Dashboard: all environments, internal users

The dashboard routes (`/fdp/api/manifest`, `/fdp/api/subsystems/:id`, `/fdp/dashboard`) are mounted in every environment. In production, they are restricted to internal users via the existing internal auth middleware. Dashboard endpoints are read-only — `fetchData` must never mutate state.

### Actions, seed/teardown: local only

Action, seed, and teardown routes are side-effectful. They are protected by paired assertions:

**1. Route-level:** These routes are only mounted when `IS_LOCAL`. No code path can reach them in a production build.

```typescript
// src/fdp/routes.ts
app.use(fdpDashboardRouter.routes()) // always mounted

if (isLocal) {
  app.use(fdpActionRouter.routes())  // local only
  app.use(fdpSeedRouter.routes())    // local only
}
```

**2. Manifest-level (actions only):** Action metadata is stripped from the manifest in production. The shell never renders action buttons outside local dev.

**3. Handler-level:** The action, seed, and teardown functions themselves assert the environment before executing.

```typescript
async execute(ctx: FDPContext) {
  assert(GlobalEnv.get().IS_LOCAL, 'action called outside local dev');
  // ...
}
```

Multiple independent checks, multiple code paths, same invariant. The routes don't exist, the manifest doesn't advertise them, and the handlers refuse to run.

## What This Enables

- Any subsystem adds pipeline visibility, seeding, and teardown by exporting an `FDPSubsystem`. No framework code touched.
- Internal users get production pipeline visibility via the same dashboard used in local dev.
- Consistent dashboard look and feel via shared render primitives.
- Per-subsystem refresh intervals (canonical queue at 5s, CH table sizes at 60s).
- Targeted seed/teardown for fast local dev loops on individual pipeline stages.
- Subsystem-specific actions for triggering operations directly from the dashboard (local dev only).
- Async action tracking with Inngest integration — know when triggered work completes.
- Future: subsystem ordering preferences, collapse/expand state, parameterized row-level actions.

## Relationship to Datadog

The OSF is not a replacement for Datadog. The two serve different purposes and operate at different levels of detail.

The FDP dashboard provides **system-level summaries**: is the canonical queue healthy, how many rows are in each ClickHouse table, when did each data source last sync. It answers "what is the overall state of the FDP right now" at a glance. The render primitives are intentionally coarse — stat grids, tables, status dots — because the dashboard is for orientation, not full investigation.

Detailed subsystem metrics belong in logs and Datadog: per-record processing latency, error rates over time, queue depth trends, p99 query duration, alerting thresholds. These are time-series concerns that require retention, aggregation, and alerting — none of which the OSF provides or should attempt to provide.

The rule of thumb: if a metric answers "what does this subsystem look like right now," it's a candidate for the FDP dashboard. Any metric surfaced on the dashboard can and probably should also be published to Datadog — dashboard metrics are a subset of all metrics, not a separate set. The dashboard is a curated view, not an alternative destination.

## Non-Goals

- Not a generic dashboard framework. The primitive set is intentionally small and opinionated.
- No dynamic plugin discovery. Subsystems are statically imported. Adding one requires a code change (by design — we want type safety and explicit registration).
- No React. The dashboard shell is vanilla HTML/JS. It ships in production but it's an internal tool, not a customer-facing UI.
