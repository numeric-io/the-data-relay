---
type: doc
description: Architecture overview of the Virtual Chart of Accounts (VCoA) CRUD system
project: fdp
created_at: 2026-02-08
tags:
  - inbox
---

# VCoA Architecture

Virtual Charts of Accounts (VCoAs) are the mechanism by which general ledger lines get bucketed into user-defined account hierarchies. A VCoA is a versioned collection of **virtual accounts**, each of which carries a [[Nexl]] expression that determines which GL lines it captures.

## Data Model

### Tables

Two tables in the data lake PostgreSQL schema (`vcoa-schema.ts`):

**`virtual_charts_of_accounts`** — the chart header, versioned via composite PK `(id, version)`.

| Column | Type | Notes |
|--------|------|-------|
| `id` | KSUID (`coa_*`) | Stable across versions |
| `version` | integer | Monotonically increasing per id |
| `name` | text | |
| `description` | text? | |
| `published` | boolean | Controls whether the chart is active |
| `status` | enum | `UNPROCESSED → BACKFILLING → READY` (or `BACKFILL_FAILED`) |
| `status_message` | text? | Human-readable status detail |
| `effective_from` | timestamp | Semantically a date — TODO: migrate to date column |
| `effective_to` | timestamp? | When set, chart stops bucketing new lines beyond this date |
| `created_at` | timestamp | |
| `modified_at` | timestamp | |
| `deleted_at` | timestamp? | Soft delete marker |

**`virtual_accounts`** — the individual buckets within a chart.

| Column | Type | Notes |
|--------|------|-------|
| `id` | KSUID (`vac_*`) | |
| `vcoa_id` | FK | Points to parent chart |
| `vcoa_version` | FK | Composite FK with vcoa_id |
| `core_account_id` | KSUID | Reference to `accounting.coreAccounts` |
| `parent_id` | KSUID? | Hierarchical parent (another virtual account) |
| `name` | text | |
| `code` | text | |
| `expression` | text | Nexl boolean expression for line matching |
| `priority` | smallint | Evaluation order among siblings |
| `class` | text | Denormalized from core account |
| `subclass` | text | Denormalized from core account |
| `monetary` | boolean | Denormalized from core account |

Priority uniqueness is enforced via two partial indexes — one for root accounts (`WHERE parent_id IS NULL`) and one for children (`WHERE parent_id IS NOT NULL`) — because NULL ≠ NULL in SQL.

### Versioning Model

Updates don't mutate in place. Each update creates a new `(id, version)` row with a full replacement set of virtual accounts:

```
Create  →  (coa_abc, v1) + [vac_1, vac_2]
Update  →  (coa_abc, v2) + [vac_3, vac_4, vac_5]   ← v1 accounts untouched
Update  →  (coa_abc, v3) + [vac_6]                  ← v2 accounts untouched
```

There is a TOCTOU window between reading `MAX(version)` and inserting `version + 1`. The composite PK prevents silent data corruption — a concurrent insert will fail with a constraint violation rather than overwriting.

### Soft Delete vs. Effective Dates

Two distinct mechanisms for removing a chart from use:

- **`deleted_at`**: Permanent removal. All versions are soft-deleted. The chart disappears from List, Get returns null. Used when the chart itself is no longer wanted.
- **`effective_to`**: Temporal deactivation. The chart stops bucketing new lines beyond this date, but remains queryable for the window between `effective_from` and `effective_to`. Used for planned lifecycle transitions.

## API Layer

Six endpoints, all `POST` under `/admin/vcoa/`:

```mermaid
flowchart LR
    Create["Create<br>(name, VAs, dates)"] --> |v1| DB[(PostgreSQL)]
    Update["Update<br>(id, name, VAs, dates)"] --> |vN+1| DB
    Get["Get<br>(id, version?)"] --> DB
    List["List<br>()"] --> DB
    Publish["Publish<br>(id, version, bool)"] --> DB
    Delete["Delete<br>(id)"] --> DB
```

| Endpoint | Semantics |
|----------|-----------|
| **Create** | Inserts version 1. Validates Nexl, hydrates denormalized fields from core accounts. |
| **Update** | Reads latest version, inserts version N+1 with full VA replacement. |
| **Get** | Fetches specific version or latest (default). Returns chart + VAs ordered by priority. |
| **List** | Returns latest non-deleted version of each chart (`DISTINCT ON (id) ORDER BY version DESC`). |
| **Publish** | Toggles `published` on a specific `(id, version)` — explicit version prevents publish-wrong-version races. |
| **Delete** | Soft-deletes all versions. Idempotent. |

### Request Validation

Two things are validated at the API boundary before hitting the store:

1. **Nexl expressions compile.** Each virtual account's `expression` is compiled via `new Nexl()` / `nexl.compile()`. Compilation failures are returned as user-friendly errors identifying the offending account by name and code.

2. **Core accounts exist.** Unique `core_account_id` values are bulk-fetched from `accounting.coreAccounts`. Missing IDs produce a 404 listing which accounts weren't found.

The denormalized fields (`class`, `subclass`, `monetary`) are hydrated server-side from the fetched core accounts — the client never sends them.

## Write Path: Backfill + Materialized View

Once a VCoA is published, a backfill workflow is triggered:

```mermaid
flowchart TD
    Publish["Publish VCoA"] --> Trigger["Inngest: VcoaBackfillTriggered"]
    Trigger --> Backfill["VcoaWriter.backfillVcoa()"]
    Backfill --> |"SELECT with CASE WHEN"| CH[(ClickHouse<br>canonical GL)]
    Backfill --> |"INSERT INTO"| VAL[(ClickHouse<br>virtualized_account_lines)]
    Trigger --> MV["Create Materialized View"]
    MV --> |"MV keyed by VCoA id<br>(not version)"| VAL
```

The query builder (`vcoa-writer.ts`, `query-builder.ts`):

1. Parses each virtual account's Nexl expression to identify referenced attributes.
2. Dynamically JOINs only the necessary attribute tags from `attributes.attribute_tags`.
3. Builds a `CASE WHEN expr1 THEN account1 WHEN expr2 THEN account2 ... ELSE core_account_id END` expression to bucket lines.
4. The materialized view is keyed by VCoA **id** (not version), so only the active version's MV processes incoming lines.

## Relationship to Attribute Tagging

VCoA and [[Attribute Tagging]] share the Nexl expression infrastructure:

| | Attribute Tagging | VCoA |
|---|---|---|
| **Expression** | `selector` (boolean) + `transformation` (value) | `expression` (boolean) |
| **Output** | Tag values on lines | Line → virtual account mapping |
| **Storage** | `attributes.attribute_tags` | `virtualized_account_lines` |
| **Priority** | Lower = higher priority | Lower = evaluated first |

VCoA expressions can reference attribute tags as identifiers, creating a dependency: attribute tagging runs first, then VCoA bucketing can use those tags in its expressions.

## Key Files

| File | Purpose |
|------|---------|
| `workspaces/api/src/admin/vcoa/` | API definitions (ArkType schemas) |
| `workspaces/backend/src/billing/svc/routes/admin/vcoa-router.ts` | Route handlers, Nexl validation, core account hydration |
| `workspaces/backend/src/db/client/lake/data-lake/control-store.ts` | Store methods (CRUD) |
| `workspaces/backend/src/db/schema-data-lake/vcoa-schema.ts` | Drizzle schema |
| `workspaces/backend/src/data-lake/vcoas/types.ts` | VcoaStatus enum, VcoaConfig types |
| `workspaces/backend/src/data-lake/query-clients/lakehouse-writer/vcoa-writer.ts` | Backfill + MV creation |
| `workspaces/backend/src/data-lake/query-clients/lakehouse-writer/query-builder.ts` | Nexl → ClickHouse SQL translation |
| `workspaces/backend/src/data-lake/data-ingestion/workflows/vcoa.ts` | Inngest backfill workflow |

## Design Decisions

1. **Composite PK `(id, version)` over row mutation.** Immutable versions give us an audit trail and make concurrent updates fail loudly instead of silently.
2. **Denormalized `class`/`subclass`/`monetary`.** Avoids a join on every read. The trade-off is staleness if a core account's classification changes — acceptable because VCoA versions are immutable snapshots.
3. **Publish targets a specific version.** Prevents the race where you intend to publish version 2 but version 3 was created in between.
4. **MV keyed by id, not version.** Only the latest published version should process incoming lines. Recreating the MV on version change swaps the bucketing logic atomically.
5. **Virtual accounts must not be empty.** Asserted in the store layer — a chart with zero buckets is never valid.
