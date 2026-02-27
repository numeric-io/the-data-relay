---
type: impl
description: Implementation plan for replacing eid with deterministic UUID5 nids across the FDP lakehouse ingestion pipeline, SQLMesh models, and query clients.
tags:
  - inbox
  - data-platform
  - clickhouse
  - numeric
spec:
project: "[[Project Crucible - FDP end-to-end testing and production readiness|Project Crucible]]"
created_at: 2026-02-26
---

## Assign NIDs to Ingested Lakehouse Objects — Implementation Plan

### Goal

Replace `eid` (external identifiers, `source:external_id` format) with `nid` (deterministic UUID5 identifiers) across the FDP lakehouse. NIDs are assigned at ingestion time and stored in a registry table, decoupling object identity from source-specific external IDs. Scope: ClickHouse + SQLMesh + TypeScript ingestion only — PostgreSQL/ledger side handled by ledgers team in parallel.

### Context

The lakehouse currently identifies every object with an `eid` string (`ramp:txn_123`, `hubspot:deal_abc`). This couples identity to source format and makes cross-system references fragile. NIDs are UUID5s generated deterministically from `(source, object_type, external_id)`, giving stable, format-agnostic identifiers.

Clean slate deployment — no data migration. Built int models are disabled (teammate handles). A `{db}.nids__registry` table is provisioned externally by the DDL runner. A ClickHouse UDF `nid(source, object_type, external_id)` is provisioned separately and computes UUID5 identically to the TypeScript `NidUUID5.make()` utility.

### Deliverables

#### 1. NID Generation Utility

**File:** `workspaces/backend/src/data-lake/nid.ts`

```typescript
import { v5 as uuidv5 } from 'uuid'

export const NUMERIC_NAMESPACE = '<fixed-uuid4>'

export class NidUUID5 {
  static make(source: string, objectType: string, externalId: string): string {
    return uuidv5(`${source}|${objectType}|${externalId}`, NUMERIC_NAMESPACE)
  }
}
```

**Design decisions:**
- Lives in `data-lake/` not `lib/` — lakehouse-specific, not a general utility.
- Named `NidUUID5` to make scope and mechanism explicit.
- Pipe-delimited name input ensures uniqueness across `(source, object_type)` pairs.
- Uses existing `uuid` v13 package (already a devDependency).

#### 2. SQLMesh NID Macro

**File:** `workspaces/data-lakehouse/macros/common/nid.py` (renamed from `eid.py`)

```python
@macro()
def nid(_evaluator, source: str, object_type: str, uid: exp.Expression) -> str:
    return f"nid('{source}', '{object_type}', toString({uid}))"

@macro()
def nullable_nid(_evaluator, source: str, object_type: str, uid: exp.Expression) -> str:
    return f"if({uid} IS NULL, NULL, nid('{source}', '{object_type}', toString({uid})))"
```

**Design decisions:**
- Wraps the ClickHouse `nid()` UDF, which computes UUID5 identically to TypeScript's `NidUUID5.make()`.
- Signature adds `object_type` parameter vs old `@eid(source, uid)` — needed for UUID5 computation.
- Used only for cross-references (e.g., line item → product nid). Models that have their own nid read it from the source table directly.

#### 3. Ingestion Pipeline

**Files:** `data-lake-object-syncer.ts`, `object-writer.ts`, `data-ingestion/types.ts`

- `DataLakeObject` type: `eid: string` → `nid: string`
- Syncer: `EID.make(source, external_id)` → `NidUUID5.make(source, objectType, external_id)`
- Object writer: source table DDL column `eid` → `nid`, stage/commit queries updated
- Registry insert: batch-insert `(source, object_type, external_id, nid)` into `nids__registry` alongside source object staging
- No registry table creation — DDL managed externally by DDL runner

#### 4. Attribute Tagging

**Files:** `attribute-tagger.ts`, `attribute-tagging/types.ts`, `accounting-date.ts`, `attribute-tag-writer.ts`

- Schema: `object_eid` → `object_nid`
- Tagger: `record.eid` → `record.nid`, `__eid` → `__nid` in nexl record mapping
- Writer DDL: `object_eid` → `object_nid` in table creation, ORDER BY, PARTITION BY

#### 5. Lakehouse Client / Query Readers

**Files:** `lakehouse-client/types.ts`, `client.ts`, `source-reader.ts`, `accounting-reader.ts`, `attribute-tag-reader.ts`

- Types: `VersionedEid` → `VersionedNid`, `countByEidSchema` → `countByNidSchema`, watermark `eid` → `nid`
- Methods: `getCanonicalByEid` → `getCanonicalByNid`, `getByEid` → `getByNid`
- Queries: `object_eid` → `object_nid`, `root_object_eid` → `root_object_nid`

#### 6. Canonical Tables + Data Lineage

**Files:** `canonical-tables/types.ts`, `quotes.ts`, `bank-lines.ts`, `billable-events.ts`, `data-lineage/types.ts`

- Base schema: `eid` → `nid`
- Cross-reference fields: `account_eid` → `account_nid`, `company_eid` → `company_nid`, `quote_line_eid` → `quote_line_nid`
- Lineage: `RootObject.eid` → `RootObject.nid`

#### 7. VCoA Query Builder

**File:** `workspaces/backend/src/data-lake/vcoas/query-builder.ts`

- `root_object_eid` → `root_object_nid` in all SQL expressions
- `object_eid` → `object_nid` in attribute tag ASOF JOIN

#### 8. S3 Import

**Out of scope** — handled in a separate work thread.

#### 9. SQLMesh Models

**Disable built int models** (5 files): add `enabled FALSE`
- `models/accounting/int/built/products.sql`
- `models/accounting/int/built/billable_events.sql`
- `models/accounting/int/built/opportunities_full.sql`
- `models/accounting/int/built/opportunities_base.sql`
- `models/accounting/int/built/opportunity_line_items.sql`

**Replace `@eid` with source table `nid`** (6 models): `@eid('source', external_id) AS eid` → `alias.nid::String AS nid`
- `int/fdp_upload/commissions.sql`, `int/fdp_upload/payroll_lines.sql`
- `int/coreapp/bank_accounts.sql`, `int/coreapp/bank_lines.sql`, `int/coreapp/match_events.sql`

**Direct passthrough rename** (~18 models): `rb.eid::String AS eid` → `rb.nid::String AS nid`
- `int/ramp/`: transactions, bills, reimbursements, transfers, cashbacks
- `int/brex/`: credit_card_transactions, cashbacks, payments, reimbursements
- `int/hubspot/`: deals, contacts, companies, products, quotes_base, discounts
- `int/stripe/balance_transactions.sql`
- `int/open_exchange_rates/fx_rates.sql`

**Cross-references** (via `@nid` macro calling ClickHouse UDF):
- `int/hubspot/line_items.sql`: `@nullable_eid('hubspot', product_id) AS product_eid` → `@nullable_nid('hubspot', 'products', product_id) AS product_nid`
- `int/coreapp/bank_lines.sql`: `account_eid` → `@nid('internal_bank', 'accounts', bl.source_account_id::String) AS account_nid`
- `int/hubspot/quotes_full.sql`: nested tuple definitions with `eid` → `nid`. Cross-refs to contacts, discounts, companies, line_items use joined source table `nid` columns directly.

**Physical properties**: all `order_by = eid` → `order_by = nid`

**Canonical models** (18): `order_by = eid` → `order_by = nid`

**Reporting models**: skip (disabled)

#### 10. Integration Tests

- `object-writer.integration.test.ts` — all `eid` → `nid` in fixtures and assertions
- `client.integration.test.ts` — all `eid` → `nid`
- `attribute-tagging/playground.ts` — test references

### Files Changed

| File                                                                   | Change                                                              |
| ---------------------------------------------------------------------- | ------------------------------------------------------------------- |
| `src/data-lake/nid.ts`                                                 | **New.** NidUUID5 utility.                                          |
| `macros/common/eid.py` → `nid.py`                                      | **Renamed.** `@nid`/`@nullable_nid` macros wrapping ClickHouse UDF. |
| `src/data-lake/data-ingestion/types.ts`                                | Modified. `eid` → `nid` in schema.                                  |
| `src/data-lake/data-ingestion/data-lake-object-syncer.ts`              | Modified. NidUUID5 generation + registry insert.                    |
| `src/data-lake/query-clients/lakehouse-writer/object-writer.ts`        | Modified. DDL, stage, commit — `eid` → `nid` + registry insert.     |
| `src/data-lake/attribute-tagging/types.ts`                             | Modified. `object_eid` → `object_nid`.                              |
| `src/data-lake/attribute-tagging/attribute-tagger.ts`                  | Modified. All eid refs → nid.                                       |
| `src/data-lake/attribute-tagging/accounting-date.ts`                   | Modified. Error message.                                            |
| `src/data-lake/query-clients/lakehouse-writer/attribute-tag-writer.ts` | Modified. DDL + queries.                                            |
| `src/data-lake/query-clients/lakehouse-client/types.ts`                | Modified. All types.                                                |
| `src/data-lake/query-clients/lakehouse-client/client.ts`               | Modified. Watermark + commit logic.                                 |
| `src/data-lake/query-clients/lakehouse-client/source-reader.ts`        | Modified. Methods + queries.                                        |
| `src/data-lake/query-clients/lakehouse-client/accounting-reader.ts`    | Modified. Methods + queries.                                        |
| `src/data-lake/query-clients/lakehouse-client/attribute-tag-reader.ts` | Modified. Queries.                                                  |
| `src/data-lake/canonical-tables/types.ts`                              | Modified. Base schema.                                              |
| `src/data-lake/canonical-tables/quotes.ts`                             | Modified. Nested eid fields.                                        |
| `src/data-lake/canonical-tables/bank-lines.ts`                         | Modified. `account_eid` → `account_nid`.                            |
| `src/data-lake/canonical-tables/billable-events.ts`                    | Modified. Cross-ref fields.                                         |
| `src/data-lake/data-lineage/types.ts`                                  | Modified. `RootObject.eid` → `.nid`.                                |
| `src/data-lake/vcoas/query-builder.ts`                                 | Modified. `root_object_eid` → `root_object_nid`.                    |
| SQLMesh int models (~25 files)                                         | Modified. eid→nid rename + @eid→@nid via UDF.                       |
| SQLMesh canonical models (18 files)                                    | Modified. order_by rename.                                          |
| Built int models (5 files)                                             | Modified. Add `enabled FALSE`.                                      |
| Integration tests (2-3 files)                                          | Modified. Test fixtures.                                            |

### Architecture Notes

```mermaid
graph TD
    A[External Source<br>Ramp, Brex, HubSpot...] -->|external_id| B[DataLakeObjectSyncer]
    B -->|NidUUID5.make<br>source + object_type + external_id| C[UUID5 NID]
    C --> D[nids__registry<br>source, object_type,<br>external_id, nid]
    C --> E[Source Table<br>nid, external_id, data...]
    E -->|SQLMesh int models<br>read nid from source| F[Int Tables<br>nid, transformed fields...]
    F -->|SQLMesh canonical models| G[Canonical Tables<br>ORDER BY nid]
    G -->|Lakehouse Client| H[Downstream Consumers]

    style D fill:#ff9,stroke:#333
    style C fill:#9f9,stroke:#333
```
