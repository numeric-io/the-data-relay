---
type: impl
description: Implementation plan for adding data lineage assertions to the FDP smoke test framework.
tags:
  - inbox
  - data-platform
  - numeric
spec:
project: "[[Project Crucible - FDP end-to-end testing and production readiness|Project Crucible]]"
created_at: 2026-02-26
---

## Data Lineage Smoke Test Assertions — Implementation Plan

### Goal

Add two data lineage assertion types to the FDP smoke test framework: (1) total active lineage link count, and (2) exhaustive verification that every root object of a given type is linked to exactly N core_lines. This closes the gap where the smoke tests validate accounting outputs but not their provenance.

### Context

The smoke test framework (`workspaces/backend/src/smoke-test/`) currently asserts only `core_lines` state — line counts and per-account balances. The data lineage system (`data_lineage.canonical_roots`) tracks provenance edges from source objects to postings, but nothing in the test framework verifies these links exist or are correct.

The join path from lineage to core_lines is: `canonical_roots.to_object_id → postings.id → core_lines.posting_id`. Both `postings.id` (`varchar(32)` via `ColumnType.ksuid()`) and `canonical_roots.to_object_id` (`text`) are string types — the join works without casting.

The `objectType` stored in `canonical_roots.to_object_type` for postings is `'postings'` (plural), as set by the `makeRootTrackedInserts` factory in `db/client/main/accounting/client.sql.ts`.

### Deliverables

#### 1. Expected JSON Schema Extension

**File:** `workspaces/backend/src/smoke-test/types.ts`

Add optional `data_lineage` section as a sibling to `core_lines` in `expectedJSONSchema`:

```typescript
const lineageLinkCountSchema = ak({
  expected: 'number',
  description: 'string',
})

const lineageCoreLinesPerRootSchema = ak({
  root_object_type: 'string',
  expected_core_lines_count: 'number',
  expected_root_count: 'number',
  description: 'string',
})

// Added to expectedJSONSchema:
'data_lineage?': {
  'link_count?': lineageLinkCountSchema,
  'core_lines_per_root?': lineageCoreLinesPerRootSchema.array(),
}
```

`core_lines_per_root` is an **array** — multi-source scenarios need to assert different root types. Mirrors the `account_balances` pattern. Each entry includes `expected_root_count` to prevent vacuous passes (0 roots → assertion trivially satisfied).

**Design decisions:**
- Top-level sibling to `core_lines` rather than nested inside it — lineage is a separate concern from accounting state.
- Both sub-assertions independently optional — scenarios can assert link count without per-root checks, or vice versa.
- No changes needed to `parseExpectedJSON()` — its custom validation only touches `account_ref` values.

#### 2. LineageStore Query Methods

**File:** `workspaces/backend/src/db/client/main/lineage/client.ts`

**New imports:** `Results` from `@numeric-io/result`, `and`/`eq` from `drizzle-orm`, `postings`/`coreLines` from `~/db/schema/accounting-schema`.

**New interface:**

```typescript
export interface CoreLinesPerRoot {
  root_object_eid: string
  core_lines_count: number
}
```

**Method `activeLinkCount(): Promise<Result<number>>`**

Simple `count(*)::int` on `canonical_roots` where `deleted_at IS NULL`. Uses `expectOne`.

**Method `coreLinesPerRoot(rootObjectType: string): Promise<Result<CoreLinesPerRoot[]>>`**

Cross-schema join query:

```sql
SELECT cr.root_object_eid, count(cl.id)::int as core_lines_count
FROM data_lineage.canonical_roots cr
INNER JOIN accounting.postings p ON cr.to_object_id = p.id
INNER JOIN accounting.core_lines cl ON cl.posting_id = p.id AND cl.deleted_at IS NULL
WHERE cr.root_object_type = $1
  AND cr.to_object_type = 'postings'
  AND cr.deleted_at IS NULL
GROUP BY cr.root_object_eid
```

Uses `expectAny` + Drizzle query builder with `sql<number>` for the count.

**Design decisions:**
- Cross-schema join in `LineageStore` is appropriate — it's the read-side lineage store, and all stores under `main` share the same connection. Both schemas exist in the same tenant database.
- `to_object_type = 'postings'` filter is a safety guard against future non-posting lineage targets.
- `count(cl.id)` rather than `count(*)` — counts actual core_lines, not join-multiplied rows.

#### 3. Assertion Logic

**File:** `workspaces/backend/src/smoke-test/phases/assert.ts`

Insert after the `account_balances` block, before `return result`. Uses `DBClient(tenantID).lineage(log)` (already imported `DBClient`).

**Link count assertion:** Query `activeLinkCount()`, compare to expected, push pass/fail to result.

**Core lines per root assertion:** Iterate the array. For each entry:
1. Query `coreLinesPerRoot(spec.root_object_type)`
2. Assert `rows.length === spec.expected_root_count` (prevents vacuous pass)
3. For each row, assert `row.core_lines_count === spec.expected_core_lines_count`

Each entry produces `1 + N` assertions (1 root count check + N per-root core_lines checks).

Follows the existing pattern: check section exists → query actual → compare → push to `AssertionResult`.

#### 4. Scenario Update

**File:** `workspaces/backend/src/smoke-test/scenarios/spend/txn-simple-expense/expected/expected.json`

Add `data_lineage` section with link count and core_lines_per_root assertions for the single Ramp CC transaction.

**Open question:** The exact `root_object_type` value needs verification — check what the Ramp pipeline passes as `RootObject.type` when creating lineage links. Likely `"credit_card_transactions"` (canonical table name) but must be confirmed before writing expected values.

### Files Changed

| File | Change |
|------|--------|
| `workspaces/backend/src/smoke-test/types.ts` | Modified. Add `data_lineage` section to `expectedJSONSchema`. |
| `workspaces/backend/src/db/client/main/lineage/client.ts` | Modified. Add `activeLinkCount()` and `coreLinesPerRoot()` methods, `CoreLinesPerRoot` interface. |
| `workspaces/backend/src/smoke-test/phases/assert.ts` | Modified. Add data lineage assertion block. |
| `workspaces/backend/src/smoke-test/scenarios/spend/txn-simple-expense/expected/expected.json` | Modified. Add `data_lineage` assertions. |

### Architecture Notes

```mermaid
flowchart LR
    subgraph "expected.json"
        A[data_lineage.link_count]
        B[data_lineage.core_lines_per_root]
    end

    subgraph "assert.ts"
        C[Link count check]
        D[Root count + per-root check]
    end

    subgraph "LineageStore"
        E[activeLinkCount]
        F[coreLinesPerRoot]
    end

    subgraph "DB Tables"
        G[canonical_roots]
        H[postings]
        I[core_lines]
    end

    A --> C --> E --> G
    B --> D --> F --> G
    F --> H
    F --> I
```
