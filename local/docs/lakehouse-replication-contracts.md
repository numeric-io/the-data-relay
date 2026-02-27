---
type: doc
description: Schema annotation pattern for managing Postgres → ClickHouse replication via ClickPipes
tags:
  - inbox
project: numeric
created_at: 2026-02-25
---

# Lakehouse Replication Contracts

Technical design doc synthesizing the schema annotation pattern for managing Postgres → ClickHouse replication via ClickPipes.

Related: [[Project Replicator - lakehouse replication contracts|Project Replicator]], [[Mission - Build the Numeric data lakehouse]], [[vcoa-architecture]], [[data-lineage-subsystem]], [[lakehouse-s3-data-exchange]], [[fdp-lakehouse-subsystem-taxonomy]]

---

## Core Idea

Declare lakehouse replication intent at the point of schema definition using function decorators on Drizzle table definitions. The schema file becomes the single source of truth for both "what is this data" and "how does it flow to the lakehouse."

## The `lakehouse()` Wrapper

A lightweight decorator that registers a Drizzle table for replication, with optional column subsetting.

```typescript
// lakehouse.ts
export const lakehouseRegistry = new Map<string, {
  table: PgTableWithColumns<any>
  columns: string[] | null  // null = all columns
}>()

export function lakehouse<
  T extends PgTableWithColumns<any>,
  Cols extends keyof T['$inferSelect'] = keyof T['$inferSelect']
>(
  table: T,
  options?: { columns?: Cols[] }
): T {
  const fullName = table._.schema
    ? `${table._.schema}.${table._.name}`
    : table._.name

  lakehouseRegistry.set(fullName, {
    table,
    columns: options?.columns as string[] ?? null
  })
  return table
}
```

Usage at the schema declaration site:

```typescript
// Replicated with column subset (e.g., exclude deleted_at, created_at)
export const coreLines = lakehouse(
  accounting.table('core_lines', { /* ... */ }),
  { columns: ['id', 'transaction_id', 'pipe_id', 'account_id', ...] }
)

// Replicated with all columns
export const entities = lakehouse(
  accounting.table('entities', { /* ... */ })
)

// Not replicated — no wrapper
export const xeroToAccountID = accounting.table('xero_to_account_id', { /* ... */ })
```

## Emergent Pattern: Colocated Lakehouse Decorators

The `lakehouse()` wrapper fits into an existing pattern alongside `makeCanonicalRootsTrackedInserts` (see [[data-lineage-subsystem]]), forming a consistent approach where all lakehouse concerns are declared alongside the table they belong to:

```typescript
// Schema declaration → what exists
export const coreLines = accounting.table('core_lines', { ... })

// Lakehouse decorator → what gets replicated
export const coreLines = lakehouse(
  accounting.table('core_lines', { ... }),
  { columns: ['id', 'transaction_id', ...] }
)

// Insert decorator → what lineage gets tracked
export const insertCoreLines = makeCanonicalRootsTrackedInserts(coreLines, {
  rootExtractor: (row) => row.posting_id
})
```

The principle: at the point of declaring your application data tables and interactions, you also decide what data is passed to the lakehouse.

## Registry-Driven Query Building

The registry enables dynamic SQL construction against replicated tables in ClickHouse, eliminating hardcoded column lists:

```typescript
// Helpers
export function getLakehouseColumns(table: PgTableWithColumns<any>): string[] {
  const entry = lakehouseRegistry.get(fullNameOf(table))
  return entry?.columns ?? Object.keys(table._.columns)
}

export function selectFrom(table: PgTableWithColumns<any>, alias: string): string {
  return getLakehouseColumns(table)
    .map(col => `${alias}.${col} as ${col}`)
    .join(',\n        ')
}

// Usage
function buildQuery(selectExpressions: string, joinClauses: string) {
  const tableName = getLakehouseTableName(coreLines)
  const query = `
    SELECT
      ${selectFrom(coreLines, 'cl')},
      ${selectExpressions}
    FROM ${tableName} AS cl
    ${joinClauses}`
  return { expression: query }
}
```

## ClickPipes Sync Endpoint

A minimal endpoint that loops the registry and ensures ClickPipes definitions exist and match:

```typescript
async function syncClickPipes() {
  for (const [fullName, { table, columns }] of lakehouseRegistry) {
    const cols = columns ?? Object.keys(table._.columns)
    const existing = await clickpipesApi.getPipe(fullName)

    if (!existing) {
      await clickpipesApi.createPipe({ table: fullName, columns: cols })
    } else if (columnsChanged(existing.columns, cols)) {
      await clickpipesApi.updatePipe(existing.id, { columns: cols })
    }
  }
}
```

## Schema Drift Detection

Rather than automating schema mutations in production, run a validation check at server startup that alerts on drift:

```typescript
async function validateLakehouseReplication() {
  for (const [fullName, { table, columns }] of lakehouseRegistry) {
    const cols = columns ?? Object.keys(table._.columns)
    const existing = await clickpipesApi.getPipe(fullName)

    if (!existing) {
      alert(`Missing clickpipe for ${fullName}`)
    } else if (columnsChanged(existing.columns, cols)) {
      alert(`Schema drift detected for ${fullName}`, {
        expected: cols,
        actual: existing.columns,
      })
    }
  }
}
```

A human then decides whether to `ALTER TABLE ADD COLUMN`, do a full table rebuild, or something else. ClickHouse schema changes (column ordering, type conversions, backfills) are too gnarly to automate blindly.

**Future possibility:** categorize changes by risk — additive changes (new nullable column) auto-apply, destructive changes (column removal, type change) alert and block.

## Known Rough Edges

These are acceptable for POC but worth tracking:

- **Schema evolution** is the biggest question mark. The registry updates automatically when code changes, but ClickPipes and the ClickHouse destination table need a migration story.
- **Registry populates at import time** — circular imports or lazy-loaded schemas could cause registration order issues.
- **No type information flows through** — the registry knows column names but not types. Generating ClickHouse DDL or validating data shapes requires pulling from `table._.columns` separately.
- **Deletion story is implicit** — removing the `lakehouse()` wrapper silently drops the table from the registry. The sync endpoint would need to handle orphaned pipes for cleanup.

## Downstream Consumers

The registry is designed to feed multiple downstream systems:

- **ClickPipes sync** — create/update replication pipes
- **SQLMesh model generation** — generate model stubs from the registry
- **ClickHouse DDL generation** — derive destination table schemas
- **Query builders** — dynamic SELECT construction (as shown above)
- **VCOA systems** — virtualized account queries that join replicated tables with canonical roots and attribute tags (see [[vcoa-architecture]], [[attribute-tagging-architecture]])
