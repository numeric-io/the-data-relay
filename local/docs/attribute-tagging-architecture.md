---
type: doc
description: Architecture overview of the Attribute Tagging system — rule-based and manual tagging of source objects
project: fdp
created_at: 2026-02-08
tags:
  - inbox
---

# Attribute Tagging Architecture

Attribute tagging assigns categorical metadata (department, revenue type, office location, etc.) to source objects ingested into the data lake. Tags flow downstream into accounting — they're the basis for dimensional analysis, VCoA bucketing, and revenue allocation.

Two tagging modes: **rule-based** (automated, [[Nexl]]-powered) and **manual** (user-set). User tags always win over rule-generated tags.

## Data Model

### PostgreSQL — Configuration

Two tables in the `attributes` schema (`attribute-tagging-schema.ts`):

**`attributeDefinitions`** — what *kind* of tag this is.

| Column | Type | Notes |
|--------|------|-------|
| `id` | KSUID (`atd_*`) | |
| `name` | text | Display name |
| `data_type` | enum | `department`, `office_location`, `revenue_type`, `equity_class`, `source_system`, `transaction_type`, `natural_category` |
| `created_at` | timestamp | |
| `deleted_at` | timestamp? | Soft delete |

**`taggingRules`** — how to compute a tag for a given source/object type.

| Column | Type | Notes |
|--------|------|-------|
| `id` | KSUID (`tgr_*`) | |
| `name` | text? | Optional display name |
| `attribute_definition_id` | FK | Which attribute this rule produces |
| `source` | enum | Data lake source (Brex, Ramp, Stripe, HubSpot, etc.) |
| `object_type` | text | e.g. `bills`, `expenses`, `transactions`, `line_items` |
| `selector` | text? | Nexl boolean expression — which objects match. Null = always matches. |
| `transformation` | text | Nexl expression — computes the tag value(s) |
| `priority` | integer | Lower = higher precedence. Auto-assigned on insert as `MAX + 1`. |
| `created_at` | timestamp | |
| `deleted_at` | timestamp? | Soft delete |

Unique constraint on `(source, object_type, attribute_definition_id, priority)` — no duplicate priorities for the same attribute/source/object combo.

### ClickHouse — Tag Storage

Tags are stored as a **bitemporal append-only event log** in `attribute_tag_events`:

| Column | Type | Notes |
|--------|------|-------|
| `id` | String | UUIDv7 with `tag_` prefix |
| `attribute_definition_id` | String | |
| `tagged_by_type` | Enum | `'rule'` or `'user'` |
| `tagged_by_id` | String | Rule ID or user placeholder |
| `object_eid` | String | Source object entity ID |
| `values` | Array(Tuple(value String, allocation Decimal(18,17))) | Multi-value with proportional split |
| `source` | String | |
| `object_type` | String | |
| `effective_from` | Date | Accounting date when tag becomes active |
| `recorded_at` | DateTime64(3) | System time — when tag was physically written |
| `event_type` | String | `'set'` or `'delete'` |

The `current_attribute_tags` view resolves current state from the event log using ReplacingMergeTree FINAL semantics — latest record per `(object_eid, attribute_definition_id, effective_from)`.

### Attribute Value Sets

Each `data_type` has a corresponding ClickHouse table of valid values (e.g. `values__departments`, `values__revenue_type`). These are unioned into a single `attribute_value_set` SQLMesh model for querying. Each value has `id`, `name`, `updated_at`, and a type-specific `data` JSON blob (e.g. `natural_category` carries `ramp_categories` and `brex_categories` arrays for cross-system mapping).

## Nexl Expressions

[[Nexl]] is the expression language used for both selectors and transformations.

### Selectors

Boolean expressions evaluated against source object fields. Wrapped in a `FilterExpression` that tests each record in a batch. Null selector = always matches.

```
amount > 100 && department_name == "Engineering"
```

### Transformations

Two flavors, surfaced in the API as a discriminated union `APITaggingRuleOutput`:

**Fixed allocation** — literal value(s) with proportional splits (must sum to 1.0):
```json
{ "type": "fixed", "values": [
    { "value": "dept_123", "allocation": "0.6" },
    { "value": "dept_456", "allocation": "0.4" }
]}
```

**Expression-based** — dynamic lookup via `mapByField`:
```json
{ "type": "expression", "sourceField": "department_name", "lookupField": "name" }
```
Internally stored as a Nexl expression like `.department_name | mapByField('name')`. At evaluation time, `mapByField` looks up the source field value in the attribute value set to resolve an ID. Throws if zero or multiple matches.

### Tag Mappers

Pluggable mapper system for complex lookups beyond simple field matching:
- `fullNameToDepartment` — resolves a user's full name to their department ID
- `createGenericMapper(dataType, values)` — dynamic registration for `mapByField`, supporting dot-notation paths and array membership checks

## Write Path

```mermaid
flowchart TD
    Trigger["Inngest: AttributeTaggingTriggered<br>(source, objectType, ingestedAt range)"]
    Init["init-attribute-tagger<br>Fetch rules, create temp table"]
    Batch["tag-batch (loop)<br>Query 1000 objects, evaluate rules,<br>insert into temp table"]
    Commit["commit-attribute-tags<br>Merge temp → live, drop temp"]
    Live["attribute_tag_events<br>(ClickHouse)"]

    Trigger --> Init --> Batch
    Batch -->|"cursor: next page"| Batch
    Batch -->|"cursor: null"| Commit --> Live
```

### Batch Processing (`NexlAttributeTagger.processBatch`)

For each batch of up to 1000 source objects:

1. Pre-fetch all attribute value sets (cached across batches).
2. For each rule (in priority order):
   - Register `mapByField` and any applicable tag mappers with the Nexl instance.
   - Evaluate selector — filter to matching objects.
   - Evaluate transformation — compute tag value(s) per matched object.
   - Extract `effective_from` from the source object's accounting date field (source/object-type specific registry in `accounting-date.ts`).
   - Insert results into the temp staging table.

### Commit & Deduplication (`tagger.commit`)

The merge from temp → live applies priority-based deduplication:

```sql
ROW_NUMBER() OVER (
  PARTITION BY object_eid, attribute_definition_id
  ORDER BY object_ingested_at DESC, priority ASC
) = 1
```

For each `(object_eid, attribute_definition_id)` pair, the **lowest priority** (highest precedence) rule wins. Additionally:

- If a tag with the same `value_hash` already exists → skip (no-op write).
- If a **user-set** tag exists for the same `(object_eid, attribute_definition_id, effective_from)` → skip. User tags are never overwritten by rules.
- Otherwise → insert a `'set'` event into `attribute_tag_events`.

The tagger is **serializable** for Inngest workflow checkpointing — `toJSON()`/`fromJSON()` preserve all state for resumption after transient failures.

## API Layer

All endpoints under `/admin/attribute-tagging/`:

### Definitions CRUD
| Endpoint | Semantics |
|----------|-----------|
| **Create** | New attribute definition (name + data_type) |
| **Get** | Single definition by ID |
| **List** | All definitions (including soft-deleted) |
| **Delete** | Soft delete |

### Rules CRUD
| Endpoint | Semantics |
|----------|-----------|
| **Create** | New rule. Auto-assigns priority. Validates Nexl expressions compile. Validates allocations sum to 1.0. |
| **Update** | Change selector + output. Validates expressions. |
| **List** | All rules for a source, joined with definition metadata, ordered by priority. |
| **Swap Priority** | Atomically swaps priorities of two rules (CASE expression UPDATE). |
| **Delete** | Soft delete. |

### Tagging Operations
| Endpoint | Semantics |
|----------|-----------|
| **Set Tags** | Manual user tagging — inserts directly to `attribute_tag_events` as `tagged_by_type='user'`. |
| **Search Source Objects** | Paginated query of source objects with current tags. Uses Nexl query expression for filtering. |
| **Describe Source Objects** | Returns Nexl-compatible field schema for a source/object type. |
| **Get Attribute Value Set** | Fetches valid values for a data type. |
| **Count Matching Accounting Lines** | Counts GL postings linked to given entity IDs. |

## Accounting Date Extraction

Each `(source, object_type)` pair has a registered accounting date field:

| Source | Object Type | Field | Type |
|--------|-------------|-------|------|
| Brex | expenses | `purchased_at` | Instant → PlainDate |
| Brex | transactions | `initiated_at_date` | PlainDate |
| HubSpot | line_items | `properties.hs_recurring_billing_start_date` | PlainDate |
| Ramp | bills, reimbursements, transactions | `accounting_date` | Instant |
| Ramp | cashbacks, transfers | `created_at` | Instant |
| Stripe | balance_transactions | `available_on` | Unix seconds |

Falls back to the `effectiveFrom` override provided in the workflow trigger if supplied.

## Relationship to VCoA

[[VCoA Architecture|VCoAs]] consume attribute tags as Nexl identifiers. The dependency chain:

```
Source Ingestion → Attribute Tagging → VCoA Bucketing
```

VCoA expressions can reference attribute tag values (e.g. `department == "dept_123"`) because attribute tags are JOINed into the bucketing query via ASOF JOINs against `attributes.attribute_tags`.

## Key Files

| File | Purpose |
|------|---------|
| `workspaces/api/src/admin/attribute-tagging/` | API definitions (ArkType schemas) |
| `workspaces/backend/src/billing/svc/routes/admin/attribute-tagging-router.ts` | Route handlers, Nexl validation, output format conversion |
| `workspaces/backend/src/db/client/lake/data-lake/control-store.ts` | Store methods (definitions + rules CRUD) |
| `workspaces/backend/src/db/schema-data-lake/attribute-tagging-schema.ts` | Drizzle schema |
| `workspaces/backend/src/data-lake/attribute-tagging/attribute-tagger.ts` | Core evaluation engine — NexlAttributeTagger |
| `workspaces/backend/src/data-lake/attribute-tagging/nexl-utils.ts` | Nexl AST utilities (filter wrapping, identifier extraction) |
| `workspaces/backend/src/data-lake/attribute-tagging/accounting-date.ts` | Source-specific accounting date extraction registry |
| `workspaces/backend/src/data-lake/attribute-tagging/tag-mapper/` | Pluggable mapper system (mapByField, fullNameToDepartment) |
| `workspaces/backend/src/data-lake/attribute-tagging/attribute-value-types.ts` | Per-data-type value schemas |
| `workspaces/backend/src/data-lake/query-clients/lakehouse-writer/attribute-tag-writer.ts` | ClickHouse write operations (temp table, merge, manual insert) |
| `workspaces/backend/src/data-lake/query-clients/lakehouse-client/attribute-tag-reader.ts` | ClickHouse read operations (value sets, hydrated tags) |
| `workspaces/backend/src/data-lake/data-ingestion/workflows/attribute-tagging.ts` | Inngest workflow |
| `workspaces/data-lakehouse/models/attributes/attribute_value_set.sql` | SQLMesh model unioning all value tables |

## Design Decisions

1. **Bitemporal event log over mutable rows.** `effective_from` (accounting time) + `recorded_at` (system time) gives full audit trail and time travel. Never lose historical state.
2. **Priority-based conflict resolution.** Multiple rules can match the same object — lowest priority number wins. Clean, deterministic, user-reorderable via swap.
3. **User tags always win.** Manual annotations are never overwritten by automated rules. Rules can be re-run freely without clobbering user intent.
4. **Temp staging table per workflow run.** Enables atomic merge, allows resumption on failure, prevents partial writes to the live table.
5. **Serializable tagger for Inngest checkpointing.** Workflow can resume mid-batch after transient failures without re-processing.
6. **Allocations must sum to 1.0.** Accounting correctness — proportional splits across multiple values must total 100%.
7. **Selector nullable = always matches.** Simplifies the common case of "tag everything from this source."
8. **`mapByField` as generic lookup.** One mechanism covers simple name→ID resolution and complex nested-path/array-membership matching. Extensible via mapper registry.
