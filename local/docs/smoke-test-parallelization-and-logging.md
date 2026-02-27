---
type: doc
description: Design doc for parallelizing the FDP smoke test runner and redirecting verbose logs to per-scenario files.
tags:
  - inbox
  - data-platform
  - numeric
project: "[[Project Crucible - FDP end-to-end testing and production readiness|Project Crucible]]"
created_at: 2026-02-20
---

# Smoke Test Parallelization and Logging

## Context

The smoke test runner (`workspaces/backend/src/smoke-test/main.ts`) currently runs scenarios sequentially — each goes through provision, setup, ingest, transform, queue, assert before the next starts. As more scenarios are added, this becomes slow.

All phases except SQLMesh transform operate on isolated per-tenant resources (separate PG databases, namespaced ClickHouse DBs), so they can run in parallel. SQLMesh should run once for all tenants since `plan` is expensive.

## Pipeline Design

Three-stage pipeline where parallel-safe phases run concurrently and SQLMesh runs once across all tenants:

```mermaid
graph TD
    subgraph "Stage 1 — Ingestion (parallel)"
        A1[Scenario A:<br>provision → setup → ingest]
        B1[Scenario B:<br>provision → setup → ingest]
        C1[Scenario N:<br>provision → setup → ingest]
    end

    subgraph "Stage 2 — SQLMesh (single)"
        T[sqlmesh plan + run<br>all tenants at once]
    end

    subgraph "Stage 3 — Accounting (parallel)"
        A3[Scenario A:<br>queue → assert]
        B3[Scenario B:<br>queue → assert]
        C3[Scenario N:<br>queue → assert]
    end

    A1 --> T
    B1 --> T
    C1 --> T
    T --> A3
    T --> B3
    T --> C3
```

Stdout shows only clean framework status lines. All verbose process logs (Drizzle queries, Inngest SDK output, etc.) go to per-scenario log files.

## Files to Modify

| File | Change |
|------|--------|
| `smoke-test/main.ts` | Restructure into 3 stages, add log file setup, update summary |
| `smoke-test/serve.ts` | Accept multiple scenarios, tenant-aware seed overrides |
| `smoke-test/phases/transform.ts` | New `runTransformAll(tenantIDs)` function, redirect stdio to log file |
| `smoke-test/provision.ts` | Add shared SQLMesh state DB provisioning |
| `smoke-test/logging.ts` | New file — file-backed Observability factory |
| `data-lakehouse/tenant_config.py` | Fix `USE_DEFAULT_SOURCES` to map all tenants, not just `LOCAL_TEST_TENANT` |

## Implementation Steps

### Step 1: Create file-backed logger (`logging.ts`)

Create `workspaces/backend/src/smoke-test/logging.ts` with a factory that returns an `Observability` instance writing to a file instead of stdout.

`@numeric-io/observability` wraps Winston. `ObservabilityWinston` accepts a raw Winston `Logger`. Create one with only a `File` transport:

```typescript
import * as fs from 'fs'
import * as path from 'path'
import winston from 'winston'
import { Observability, ObservabilityWinston } from '@numeric-io/observability'

const LOGS_DIR = path.resolve(process.cwd(), 'smoke-test-logs')

export function initLogsDir(): void {
  if (fs.existsSync(LOGS_DIR)) fs.rmSync(LOGS_DIR, { recursive: true })
  fs.mkdirSync(LOGS_DIR, { recursive: true })
}

export function getLogsDir(): string { return LOGS_DIR }

export function createFileLogger(name: string): Observability {
  const logPath = path.join(LOGS_DIR, `${name}.log`)
  const logger = winston.createLogger({
    level: 'debug',
    format: winston.format.combine(winston.format.timestamp(), winston.format.simple()),
    transports: [new winston.transports.File({ filename: logPath })],
  })
  return new ObservabilityWinston(logger, { service: 'smoke-test' })
}

export function getLogPath(name: string): string {
  return path.join(LOGS_DIR, `${name}.log`)
}
```

Reuses the same `ObservabilityWinston` pattern as `base-observability.ts` and `sim-observability.ts`.

### Step 2: Tenant-aware seed fetcher overrides (`serve.ts`)

**Problem:** `overrideFetcherFactories(source, factories)` in `registry.ts` stores overrides keyed only by source. Two Ramp scenarios would clobber each other.

**Fix:** Change `startSmokeInngestServer` to accept all scenarios at once. For each source, register a single composite factory that dispatches by `context.tenantID`:

```typescript
// Build per-tenant fetcher maps: source → tenantID → objectType → fetcher
// Then register ONE factory per source that routes by tenantID:
const factory: ObjectFetcherFactory = async (context) => {
  const fetcher = tenantFetchers.get(context.tenantID)
  if (!fetcher) throw new Error(`No seed fetcher for tenant ${context.tenantID}`)
  return Results.ok(fetcher)
}
overrideFetcherFactories(source, { [objectType]: factory })
```

Signature change: `startSmokeInngestServer(seedPath: string)` becomes `startSmokeInngestServer(scenarios: { tenantID: string, seedPath: string, source: string }[])`. Registers ALL seed overrides before starting the Koa server.

**Key detail:** `ObjectFetcherFactory` already receives `{ tenantID, log }` context (`registry.ts:13-16`), so no change to the registry interface is needed.

### Step 3: Shared SQLMesh state DB (`provision.ts`)

Add a `provisionSqlmeshStateDb()` function that creates a `smoke_sqlmesh_state` database on the lake PG port. Called once before Stage 2. Reuses the existing `createPgDatabase` helper already in `provision.ts`.

### Step 4: Multi-tenant transform (`transform.ts`)

Replace single-tenant `runTransform` with `runTransformAll(tenantIDs, logFilePath)`:

```typescript
export async function runTransformAll(tenantIDs: string[], logFilePath: string): Promise<void> {
  const lakehouseDir = path.resolve(process.cwd(), '../data-lakehouse')
  const logFd = fs.openSync(logFilePath, 'w')

  const env = {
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
  }

  execSync('uv run sqlmesh plan --auto-apply --no-prompts', {
    cwd: lakehouseDir, env, stdio: ['ignore', logFd, logFd], timeout: 300_000,
  })
  execSync('uv run sqlmesh run --ignore-cron', {
    cwd: lakehouseDir, env, stdio: ['ignore', logFd, logFd], timeout: 300_000,
  })
  fs.closeSync(logFd)
}
```

Key env vars:

- `TENANTS=t1,t2,...` — already supported by `get_tenant_ids()` which does `.split(",")` (`data-lakehouse/common/env.py:14`)
- `USE_DEFAULT_SOURCES=1` — triggers the default sources path in `tenant_config.py`
- No `RUN_AS_TENANT` — only used for `@for_tenant()` models (Built, Numeric), irrelevant for smoke tests
- Shared `smoke_sqlmesh_state` state DB instead of per-tenant

### Step 5: Fix `USE_DEFAULT_SOURCES` for multi-tenant (`tenant_config.py`)

In `workspaces/data-lakehouse/tenant_config.py:55-56`, change:

```python
if env_var_optional("USE_DEFAULT_SOURCES"):
    return {LOCAL_TEST_TENANT: DEFAULT_SOURCES}
```

to:

```python
if env_var_optional("USE_DEFAULT_SOURCES"):
    return {tid: DEFAULT_SOURCES for tid in get_tenant_ids()}
```

This ensures all smoke test tenant IDs get mapped to their sources, not just `LOCAL_TEST_TENANT`.

### Step 6: Restructure `main.ts` into three stages

Replace the sequential `for` loop with:

```typescript
async function main(): Promise<void> {
  // ... preflight, discover scenarios (unchanged) ...

  initLogsDir()
  await provisionSqlmeshStateDb()

  // Stage 1: parallel pre-SQLMesh
  console.log('\nStage 1: Ingestion (parallel)')
  const inngestServer = await startSmokeInngestServer(scenarios)
  dataLakeInngest.setEventKey('smoke-test')

  const preResults = await Promise.allSettled(
    scenarios.map(s => runPreTransform(s))
  )
  inngestServer.close()

  // Collect successful scenarios + their SetupResults
  // Mark failed scenarios in results map

  // Stage 2: single SQLMesh
  console.log('\nStage 2: SQLMesh (all tenants)')
  const tenantIDs = readyScenarios.map(s => s.tenantID)
  await runTransformAll(tenantIDs, getLogPath('sqlmesh'))

  // Stage 3: parallel post-SQLMesh
  console.log('\nStage 3: Accounting (parallel)')
  const postResults = await Promise.allSettled(
    readyScenarios.map(s => runPostTransform(s, setupResults.get(s.name)!))
  )

  printSummary(results)
}
```

Factor `runScenario` into two functions:

- **`runPreTransform(scenario)`** — provision + setup + ingest. Creates file-backed logger via `createFileLogger(scenario.name)`. Returns `{ setupResult }` or error.
- **`runPostTransform(scenario, setupResult)`** — queue + assert. Reuses same log file. Returns `ScenarioResult`.

Framework status lines (`[provision] OK`, `[ingest] FAIL`, etc.) stay on stdout with scenario name prefix. The `log` (Observability) object passed to phase functions writes to the file.

### Step 7: Summary with log file paths and failure tails

In `printSummary`:

- On failure/error, print the last ~20 lines of the relevant log file to stdout.
- Always list log file paths at the end.

## Stdout Output Format

```
Smoke Test
=======================================================
[preflight]  OK  Docker services reachable

Discovered 3 scenario(s): ramp-credit-cards, brex-bills, ...

Stage 1: Ingestion (parallel)
  ramp-credit-cards     [provision]  OK
  ramp-credit-cards     [setup]      OK
  brex-bills            [provision]  OK
  ramp-credit-cards     [ingest]     OK
  brex-bills            [setup]      OK
  brex-bills            [ingest]     OK

Stage 2: SQLMesh (all tenants)
  [transform]  OK

Stage 3: Accounting (parallel)
  ramp-credit-cards     [queue]      OK
  ramp-credit-cards     [assert]     OK  3/3 assertions passed
  brex-bills            [queue]      OK
  brex-bills            [assert]     OK  2/2 assertions passed

Results
-------------------------------------------------------
  ✔ ramp-credit-cards          3/3 assertions passed
  ✔ brex-bills                 2/2 assertions passed

Logs: smoke-test-logs/
  ramp-credit-cards.log
  brex-bills.log
  sqlmesh.log
```
