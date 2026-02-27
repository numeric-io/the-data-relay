---
type: impl
description: Three-stage parallel smoke test pipeline — parallel ingestion, single SQLMesh, parallel accounting.
tags:
  - inbox
  - data-platform
  - numeric
  - typescript
spec: "[[docs/smoke-test-parallelization-and-logging|Smoke Test Parallelization and Logging]]"
project: "[[Project Crucible - FDP end-to-end testing and production readiness|Project Crucible]]"
created_at: 2026-02-20
---

## Parallelize Smoke Test Scenarios — Implementation Plan

### Goal

Restructure the smoke test runner from sequential per-scenario execution into a three-stage pipeline where parallel-safe phases run concurrently and SQLMesh runs once for all tenants. This reduces wall-clock time proportionally to the number of scenarios while keeping stdout output readable via scenario-prefixed status lines.

### Context

The runner (`workspaces/backend/src/smoke-test/main.ts`) currently runs scenarios in a sequential `for` loop. Each scenario goes through provision → setup → ingest → transform → queue → assert before the next starts. All phases except SQLMesh transform operate on isolated per-tenant resources (separate PG databases, namespaced ClickHouse DBs), so they can safely run in parallel. SQLMesh should run once because `plan` is expensive.

The file-backed logging layer is already in place (`logging.ts`, `base-observability.ts` override). This plan builds on that foundation.

Key constraints discovered during exploration:
- `overrideFetcherFactories(source, factories)` in `registry.ts` stores overrides keyed **only by source** — two Ramp scenarios would clobber each other.
- `ObjectFetcherFactory` receives `{ tenantID, log }` context (`registry.ts:13-16`), so tenant-dispatching composite factories are feasible without changing the registry interface.
- `SeedFileFetcher` is single-use (`consumed` flag) — each tenant needs its own instances.
- `setBaseObservabilityFactory` is a global singleton — can't route per-tenant under parallelism. Solution: one shared `inngest.log` for all `baseObservability()` calls, per-scenario files for direct `log` usage.
- `tenant_config.py`'s `USE_DEFAULT_SOURCES` path hardcodes `{LOCAL_TEST_TENANT: DEFAULT_SOURCES}` — needs to map all tenants from `get_tenant_ids()`.

### Deliverables

#### 1. Tenant-aware seed fetcher overrides

**File:** `workspaces/backend/src/smoke-test/serve.ts`

Change `startSmokeInngestServer(seedPath: string)` → `startSmokeInngestServer(scenarios: ScenarioSeedInfo[])`.

Replace `registerSeedOverrides(seedPath)` with `registerAllSeedOverrides(scenarios)` that builds composite factories dispatching by `context.tenantID`:

```typescript
type ScenarioSeedInfo = { tenantID: string; seedPath: string; source: DataLakeSource }

function registerAllSeedOverrides(scenarios: ScenarioSeedInfo[]): void {
  const bySource = new Map<DataLakeSource, { tenantID: string; fetchers: SeedFileFetcher[] }[]>()

  for (const s of scenarios) {
    const seedJSON: SeedFileJSON = JSON.parse(fs.readFileSync(s.seedPath, 'utf-8'))
    const fetchers = SeedFileFetcher.fromJSON(seedJSON)
    const source = seedJSON.source as DataLakeSource
    if (!bySource.has(source)) bySource.set(source, [])
    bySource.get(source)!.push({ tenantID: s.tenantID, fetchers })
  }

  for (const [source, entries] of bySource) {
    // objectType → tenantID → fetcher
    const objectTypeMap = new Map<string, Map<string, SeedFileFetcher>>()
    for (const entry of entries) {
      for (const fetcher of entry.fetchers) {
        if (!objectTypeMap.has(fetcher.getObjectType())) objectTypeMap.set(fetcher.getObjectType(), new Map())
        objectTypeMap.get(fetcher.getObjectType())!.set(entry.tenantID, fetcher)
      }
    }

    const factories: Record<string, ObjectFetcherFactory> = {}
    for (const [objectType, tenantMap] of objectTypeMap) {
      factories[objectType] = async (context) => {
        const fetcher = tenantMap.get(context.tenantID)
        assert(fetcher, `No seed fetcher for tenant ${context.tenantID}, objectType ${objectType}`)
        return Results.ok(fetcher)
      }
    }
    overrideFetcherFactories(source, factories)
  }
}
```

**Design decisions:**
- Dispatches by `context.tenantID` at factory invocation time — no change to the `ObjectFetcherFactory` type or `registry.ts`.
- Each tenant gets its own `SeedFileFetcher` instances via separate `fromJSON` calls, avoiding the single-use `consumed` flag problem.

#### 2. Multi-tenant transform

**File:** `workspaces/backend/src/smoke-test/phases/transform.ts`

Replace `runTransform(log, tenantID)` with `runTransformAll(tenantIDs: string[], log: Observability)`:

```typescript
export async function runTransformAll(tenantIDs: string[], log: Observability): Promise<void> {
  const lakehouseDir = path.resolve(process.cwd(), '../data-lakehouse')
  const logFd = fs.openSync(getLogPath('sqlmesh'), 'w')

  const env: Record<string, string> = {
    ...process.env,
    TENANTS: tenantIDs.join(','),
    USE_DEFAULT_SOURCES: '1',
    CLICKHOUSE_HOST: 'localhost',
    CLICKHOUSE_PORT: String(CLICKHOUSE_HTTP_PORT),
    CLICKHOUSE_SQLMESH_USERNAME: 'default',
    CLICKHOUSE_SQLMESH_PASSWORD: '',
    LAKEHOUSE_SQLMESH_STATE_DB: 'smoke_sqlmesh_state',
    LAKEHOUSE_SQLMESH_STATE_USER: LOCAL_PG_USER,
    LAKEHOUSE_SQLMESH_STATE_PASSWORD: LOCAL_PG_PASSWORD,
    LAKEHOUSE_SQLMESH_STATE_HOST: 'localhost',
    LAKEHOUSE_SQLMESH_STATE_PORT: String(DB_LAKE_PORT),
  } as Record<string, string>

  // ... execSync calls with stdio: ['ignore', logFd, logFd] ...
}
```

**Design decisions:**
- `TENANTS` = comma-separated list — already supported by `get_tenant_ids()` which does `.split(",")`.
- `USE_DEFAULT_SOURCES=1` — bypasses ClickHouse config query (smoke tenants don't have real config).
- No `RUN_AS_TENANT` — only used for `@for_tenant()` models (Built, Numeric), irrelevant for smoke tests.
- Shared `smoke_sqlmesh_state` DB instead of per-tenant state DBs.

#### 3. Shared SQLMesh state DB provisioning

**File:** `workspaces/backend/src/smoke-test/provision.ts`

Add `provisionSqlmeshStateDb()` — creates a `smoke_sqlmesh_state` database on the lake PG port. Reuses the existing `createPgDatabase(host, port, dbName, log)` helper. Called once in `main()` before Stage 2.

#### 4. Fix `USE_DEFAULT_SOURCES` for multi-tenant

**File:** `workspaces/data-lakehouse/tenant_config.py` (lines 55-56)

```python
# Before:
if env_var_optional("USE_DEFAULT_SOURCES"):
    return {LOCAL_TEST_TENANT: DEFAULT_SOURCES}

# After:
if env_var_optional("USE_DEFAULT_SOURCES"):
    return {tid: DEFAULT_SOURCES for tid in get_tenant_ids()}
```

#### 5. Progress callback for ingest polling

**File:** `workspaces/backend/src/smoke-test/phases/ingest.ts`

Add optional `onProgress?: (message: string) => void` parameter. Replace `console.log` calls inside the function with `onProgress?.(msg)`. The caller in `main.ts` passes a callback that includes the scenario name prefix.

#### 6. Three-stage `main.ts`

**File:** `workspaces/backend/src/smoke-test/main.ts`

**Status helper** for scenario-prefixed output:

```typescript
function status(scenario: string, phase: string, msg: string): void {
  const paddedPhase = `[${phase}]`.padEnd(14)
  console.log(`  ${scenario.padEnd(24)} ${paddedPhase} ${msg}`)
}
```

**Factor `runScenario` into two functions:**

- `runPreTransform(scenario, log)` — provision + setup + ingest. Returns `SetupResult` or throws `PhaseError`.
- `runPostTransform(scenario, setupResult, log)` — queue + assert. Returns `ScenarioResult` or throws `PhaseError`.

`PhaseError extends Error` with a `phase: string` field for clean error tracking in the `Promise.allSettled` results.

**New `main()` flow:**

```typescript
async function main(): Promise<void> {
  // Preflight, initLogsDir(), discoverScenarios() (unchanged)

  const sharedLog = createFileLogger('inngest')
  setBaseObservabilityFactory(() => sharedLog)

  const scenarioLogs = new Map<string, Observability>()
  for (const s of scenarios) {
    scenarioLogs.set(s.name, createFileLogger(s.name))
  }

  await provisionSqlmeshStateDb()

  // Stage 1: parallel pre-SQLMesh
  console.log('\nStage 1: Ingestion (parallel)')
  const inngestServer = await startSmokeInngestServer(
    scenarios.map(s => ({ tenantID: s.tenantID, seedPath: s.seedPath, source: s.source }))
  )
  dataLakeInngest.setEventKey('smoke-test')

  const preResults = await Promise.allSettled(
    scenarios.map(s => runPreTransform(s, scenarioLogs.get(s.name)!))
  )
  inngestServer.close()

  // Collect successful scenarios
  const readyScenarios = []
  const setupResults = new Map<string, SetupResult>()
  for (let i = 0; i < scenarios.length; i++) { /* ... */ }

  // Stage 2: single SQLMesh
  if (readyScenarios.length > 0) {
    console.log('\nStage 2: SQLMesh (all tenants)')
    await runTransformAll(readyScenarios.map(s => s.tenantID), ...)
  }

  // Stage 3: parallel post-SQLMesh
  if (readyScenarios.length > 0) {
    console.log('\nStage 3: Accounting (parallel)')
    const postResults = await Promise.allSettled(
      readyScenarios.map(s => runPostTransform(s, setupResults.get(s.name)!, scenarioLogs.get(s.name)!))
    )
  }

  setBaseObservabilityFactory(null)
  closeAllLoggers()
  printSummary(results)
}
```

**Design decisions:**
- `Promise.allSettled` (not `Promise.all`) — one scenario failure doesn't abort others.
- Shared `inngest.log` for all `baseObservability()` calls — can't route per-tenant via global factory without `AsyncLocalStorage`. Per-scenario files handle the `log` object passed directly to phase functions.
- Inngest server started once for all scenarios, closed after Stage 1.
- Transform failure marks all remaining scenarios as errored (SQLMesh is all-or-nothing).

### Stdout Output Design

```
Stage 1: Ingestion (parallel)
  ramp-credit-cards      [provision]  ...
  ramp-cc-spending       [provision]  ...
  ramp-credit-cards      [provision]  OK
  ramp-cc-spending       [provision]  OK
  ramp-credit-cards      [ingest]     ...  Polling for completion
  ramp-credit-cards      [ingest]     ...  Still polling (10s elapsed)
  ramp-credit-cards      [ingest]     OK

Stage 2: SQLMesh (all tenants)
  [transform]  ...  sqlmesh plan --auto-apply
  [transform]  ...  sqlmesh run --ignore-cron
  [transform]  OK

Stage 3: Accounting (parallel)
  ramp-credit-cards      [queue]      OK
  ramp-credit-cards      [assert]     OK  3/3 assertions passed
```

Parallel stages use scenario-prefixed lines. Stage 2 (single) has no prefix. Ingest polling emits progress every ~10s via `onProgress` callback.

### Files Changed

| File | Change |
|------|--------|
| `workspaces/backend/src/smoke-test/main.ts` | Three-stage pipeline, `status()` helper, `runPreTransform`/`runPostTransform`, `PhaseError` |
| `workspaces/backend/src/smoke-test/serve.ts` | Accept all scenarios, composite tenant-dispatching factories |
| `workspaces/backend/src/smoke-test/phases/transform.ts` | `runTransformAll(tenantIDs, log)`, `USE_DEFAULT_SOURCES=1`, shared state DB |
| `workspaces/backend/src/smoke-test/phases/ingest.ts` | Add `onProgress` callback, remove direct `console.log` |
| `workspaces/backend/src/smoke-test/provision.ts` | Add `provisionSqlmeshStateDb()` |
| `workspaces/data-lakehouse/tenant_config.py` | `USE_DEFAULT_SOURCES` maps all tenants |

### Architecture Notes

```mermaid
graph TD
    subgraph "Stage 1 — Ingestion (parallel)"
        A1["Scenario A:<br>provision → setup → ingest"]
        B1["Scenario B:<br>provision → setup → ingest"]
    end

    subgraph "Stage 2 — SQLMesh (single)"
        T["sqlmesh plan + run<br>all tenants at once"]
    end

    subgraph "Stage 3 — Accounting (parallel)"
        A3["Scenario A:<br>queue → assert"]
        B3["Scenario B:<br>queue → assert"]
    end

    A1 --> T
    B1 --> T
    T --> A3
    T --> B3
```
