---
type: impl
description: Implementation plan for the Data Lineage FDP dashboard subsystem.
tags:
  - inbox
  - numeric
  - data-engineering
spec:
project: "[[Project Omega - FDP subsystems framework|Project Omega]]"
created_at: 2026-02-11
---

## Data Lineage Subsystem — Implementation Plan

### Goal

Add a new lakehouse subsystem to the FDP dashboard that surfaces the data lineage system — the edges between source business objects (quotes, bills, etc.) and the accounting entries they produce (postings).

### Context

The data lineage system records provenance links in `data_lineage.canonical_roots`. Each row is an edge: a root object (source business object identified by EID + type) linked to a target object (currently postings). Links are created at write time via the `makeRootTrackedInserts` factory. The system supports soft deletion (`deleted_at`).

No read client existed for the lineage table — all reads went through ClickHouse queries or raw SQL. The write path lived in `~/db/client/data-lineage/factory.ts`.

### Deliverables

#### 1. `LineageStore` — read-only database client

**File:** `workspaces/backend/src/db/client/main/lineage/client.ts`

Extends `PostgresBaseClient` to match the pattern used by `AccountingStore`, `ConfigStore`, etc. Three read methods:

- **`countsByRootObjectType()`** — `GROUP BY root_object_type` with active/deleted split via conditional `count()`. Returns `RootTypeCounts[]`.
- **`countsByTargetObjectType()`** — `GROUP BY to_object_type`, active links only. Returns `TargetTypeCounts[]`.
- **`recentLinks(limit)`** — Latest N links by `created_at DESC`, active only. Returns `RecentLink[]` (type derived from schema via `Pick<>`).

All methods use `this.expectAny()` for zero-or-more semantics. Query keys follow the `lineage.<method>` pattern.

**Design decisions:**
- `RecentLink` uses `Pick<typeof lineageRoots.$inferSelect, ...>` to avoid Temporal type mismatches — the schema defines `created_at` as `Temporal.Instant` via a custom column type.
- Read-only: no inserts, no transactions. The existing factory handles writes.

#### 2. Store wiring

**File:** `workspaces/backend/src/db/client/index.ts`

- Import `LineageStore`
- Add `lineage(): LineageStore` accessor to `MainDatabase` class (same `new LineageStore(this.conn, this.log)` pattern as other stores)
- Add `lineage` to the `DBClient` helper object

#### 3. `dataLineageSubsystem` — dashboard definition

**File:** `workspaces/backend/src/fdp/subsystems/data-lineage.ts`

- **Domain:** `lakehouse`, **Type:** `processing`
- **Layout:** `half`, **Refresh:** 30s
- `fetchData` calls all three `LineageStore` methods in parallel via `Promise.all`
- `renderSpec` renders four sections:
  1. **Overview** — stat-grid with total active/deleted links, distinct root types, distinct target types
  2. **Links by Root Object Type** — table with root type, active count, deleted count
  3. **Links by Target Object Type** — table with target type, total count
  4. **Recent Links** — table with root type, root EID, target type, target ID, created timestamp

**Registration:** Added to `routes.ts` after `rtpSubsystem`, before `lakehouseInfraSubsystem`. Lineage is cross-cutting metadata that logically sits after the transformation pipelines but before infrastructure health.

### Files Changed

| File | Change |
|------|--------|
| `workspaces/backend/src/db/client/main/lineage/client.ts` | **New.** LineageStore with three read methods. |
| `workspaces/backend/src/db/client/index.ts` | Import LineageStore, add `.lineage()` to MainDatabase + DBClient. |
| `workspaces/backend/src/fdp/subsystems/data-lineage.ts` | **New.** Subsystem definition with fetchData + renderSpec. |
| `workspaces/backend/src/fdp/routes.ts` | Import and register `dataLineageSubsystem`. |

### Architecture Notes

```mermaid
graph TD
    A[Source Objects<br>quotes, bills, etc.] -->|makeRootTrackedInserts| B[data_lineage.canonical_roots<br>PostgreSQL]
    B -->|CDC replication| C[data_lineage__canonical_roots<br>ClickHouse]
    B -->|LineageStore reads| D[FDP Dashboard<br>Data Lineage subsystem]
    C -->|JOIN in SQLMesh| E[core_lines_with_roots<br>reporting model]
    C -->|JOIN in VCoA| F[VCoA query builder<br>attribute enrichment]
```

The `LineageStore` reads directly from PostgreSQL — this is the source of truth for lineage data. ClickHouse has a replicated copy used for analytical joins (VCoA, SQLMesh models), but the dashboard queries Postgres for operational visibility.
