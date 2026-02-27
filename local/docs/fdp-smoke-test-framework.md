---
type: doc
description: Design spec for the FDP end-to-end smoke test framework — exercises the full pipeline from ingestion through core_lines with real infrastructure (Docker ClickHouse + Postgres).
tags:
  - inbox
  - numeric
  - data-platform
project: "[[Project Crucible - FDP end-to-end testing and production readiness|Project Crucible]]"
created_at: 2026-02-19
---

# Smoke Test Framework for End-to-End FDP Pipeline

## Context

The FDP has strong unit-level test coverage via NTL checkpoint tests, but no end-to-end test that exercises the full data pipeline: **ingestion → SQLMesh transformation → canonical queue → accounting handlers → core_lines**. NTL tests use PGLite and bypass ClickHouse entirely, so the data lake → accounting bridge is untested in an integrated fashion.

This plan creates a local smoke test framework that feeds seed data through the real pipeline and asserts on the resulting `core_lines`. The first scenario targets **Ramp credit card transactions** through the **Spend module**, with support for **attributes and VCOAs** included in a fast follow implementation.

### How NTL Tests Differ from Smoke Tests

NTL checkpoint tests and smoke tests both call the same domain functions (e.g., `createCreditCardTransaction()`), but they enter from different points:

```
NTL checkpoint tests exercise this:
┌──────────────────────────────────┐
│  NTL command args                │
│    → domain function (e.g.       │
│      createCreditCardTransaction)│
│      → Poster.post()             │
│        → core_lines              │
└──────────────────────────────────┘

Smoke tests exercise this:
┌──────────────────────────────────────────────────────────────┐
│  Seed JSON (API response shape)                              │
│    → SeedFileFetcher (IObjectFetcher)                        │
│      → DataLakeObjectSyncer → LakehouseObjectWriter          │
│        → ClickHouse source tables                            │
│          → SQLMesh (int → canonical models)                  │
│            → CanonicalQueueSource (CH → PG queue)            │
│              → CanonicalQueueSink                            │
│                → SnapshotCache.populate() (CH read)          │
│                  → Handler.onCreate()                        │
│                    → domain function                         │
│                      → Poster.post()                         │
│                        → core_lines                          │
└──────────────────────────────────────────────────────────────┘
```

| Aspect                | NTL Checkpoint Tests                           | Smoke Tests                                                                  |
| --------------------- | ---------------------------------------------- | ---------------------------------------------------------------------------- |
| **Database**          | PGLite (in-process)                            | Docker Postgres (real)                                                       |
| **ClickHouse**        | Completely absent                              | Docker ClickHouse (real)                                                     |
| **SQLMesh**           | Not involved                                   | Real `sqlmesh plan + run`                                                    |
| **Data ingestion**    | N/A — commands take explicit args              | `SeedFileFetcher` → `DataLakeObjectSyncer` → `LakehouseObjectWriter`         |
| **Canonical queue**   | Not involved                                   | Real source + sink                                                           |
| **Handler code**      | Bypassed — NTL calls domain functions directly | Exercised — sink dispatches to handlers                                      |
| **Config resolution** | NTL passes explicit args                       | Handler resolves from `syncInConfig`                                         |
| **Attributes/VCOA**   | No NTL commands exist for these                | Full pipeline (fast follow): tagging during ingestion, MV creation, backfill |

---

## Scenario Format

Scenarios are defined as a **YAML orchestration file** paired with **JSON data files**. The YAML is a pure sequence of phases — it contains no inline data. All data (seed objects, assertions) lives in JSON files referenced by relative path.

### Scenario Directory Structure

```
workspaces/backend/smoke-scenarios/
└── ramp-credit-cards/
    ├── scenario.yaml          # Phase sequence (pure orchestration)
    ├── seed/
    │   ├── ramp-batch-1.json  # Seed data (Ramp API response shape)
    │   └── ramp-batch-2.json  # Second batch (for incremental scenarios)
    └── expected/
        ├── after-batch-1.json # Assertions after first batch
        └── after-batch-2.json # Assertions after second batch
```

### Scenario YAML Format

The scenario file is an ordered list of phases. The runner executes them sequentially, top to bottom.

```yaml
# scenarios/spend/ramp-credit-cards/scenario.yaml

name: ramp-credit-cards
tenant: smoke_ramp_cc
description: Ramp credit card transactions -> Spend module -> core_lines

phases:
  - ingest:         ./seed/ramp-batch-1.json
  - transform
  - process_queue
  - assert:         ./expected/after-batch-1.json
```

### Key Properties of the Phase Model

**Phases are an ordered, repeatable list.** Any phase can appear multiple times in any order. The runner is a simple `for` loop — no state machine, no special modes. This enables:

- **Multi-batch ingestion:** `ingest` → `transform` → `process_queue` → `assert` → `ingest` (more data) → `transform` → `process_queue` → `assert`
- **Incremental assertions:** `assert` at any point to verify intermediate state
- **Resilience testing:** `process_queue` when nothing has been ingested — should be a no-op, not an error

---

## Architecture

```mermaid
flowchart TD
  subgraph runner["Smoke Test Runner (TypeScript)"]
    provision["0. Provision<br>Create tenant: PG databases + CH databases + secrets<br>(unique tenant per scenario, full stack isolation)"]
    provision --> phases

    subgraph phases["For each phase in scenario.yaml"]
      direction TB
      setup["setup<br>Run NTL init, seed sync-in config"]
      ingest["ingest<br>SeedFileFetcher → DataLakeObjectSyncer → ClickHouse"]
      transform["transform<br>Shell out to sqlmesh plan + run"]
      queue["process_queue<br>CanonicalQueueSource → PG queue → Sink → core_lines"]
      assert_phase["assert<br>Query PG + CH, diff vs expected JSON"]

      setup --> ingest --> transform --> queue --> assert_phase
    end
  end
```

**Infrastructure required:** `docker compose --profile lakehouse up -d` — brings up ClickHouse, MinIO, and both Postgres containers (`fdp_db` and `db_lake`).

### Key Design Decisions

- **Docker Postgres instead of PGLite** — since Docker ClickHouse is already required, the overhead of Docker PG is negligible. Real Postgres is more realistic and avoids PGLite-specific edge cases. The existing `fdp_db` container (port 8882) hosts the GL databases.
- **Unique tenant per scenario** — each scenario gets a dedicated tenant ID (e.g., `smoke_ramp_cc`). This leverages the full stack's existing tenant isolation: separate PG logical databases and `{tenantID}_*` ClickHouse databases. No cleanup needed — test data persists for debugging.
- **No cleanup by design** — databases are left behind after test runs. Developers can connect to a scenario's PG database or ClickHouse databases to inspect results. A `--clean` flag can optionally drop stale smoke test databases.
- **Docker ClickHouse for all phases** — required because SQLMesh needs a real ClickHouse server, and the canonical queue source reads from ClickHouse canonical tables.
- **NTL setup files** for entity/account creation — reus
- **Bypass Inngest** — calls underlying functions directly. This avoids the need to coordinate timed execution of the data inngestion and SQLMesh transform phases.
- **YAML as pure orchestration** — scenario files contain only the phase sequence and relative paths to JSON data files. All actual data (seed objects, config, assertions) lives in JSON. This keeps the YAML scannable and prevents it from becoming unreadable as data grows.
- **Phases are repeatable** — any phase can appear multiple times in any order. The runner is a simple sequential loop. No special "multi-batch" mode — just list the phases you want.

---

## Tenant Isolation Strategy

Each smoke test scenario is mapped to a unique tenant. The full stack already handles tenant isolation at every layer:

| Layer | Isolation Mechanism | Smoke Test Tenant: `smoke_ramp_cc` |
|-------|---------------------|------------------------------------|
| Postgres (GL) | Separate logical database in `fdp_db` | `CREATE DATABASE smoke_ramp_cc` in `fdp_db` container (port 8882) |
| Postgres (DataLake) | Separate logical database in `db_lake` | `CREATE DATABASE smoke_ramp_cc` in `db_lake` container (port 8883) |
| ClickHouse | `{tenantID}_{suffix}` databases | `smoke_ramp_cc_source`, `smoke_ramp_cc_accounting` (SQLMesh), `smoke_ramp_cc_attributes`, `smoke_ramp_cc_reporting` (created by template; only `_reporting` written to by VCOA phase), `smoke_ramp_cc_replicated_gl`, `smoke_ramp_cc_replicated_control` (facades) |
| SQLMesh | `RUN_AS_TENANT` env var + blueprint system | Compiles models only for `smoke_ramp_cc` |
| Secrets | `TenantSecretsManager` per tenantID | Programmatic registration (see below) |

**Tenant naming convention:** `smoke_{scenario_name}` (e.g., `smoke_ramp_cc`, `smoke_stripe_payments`). Deterministic names mean re-running a scenario overwrites the same databases — useful for iteration.

### Programmatic Secret Registration

`TenantSecretsManager.initializeForTenantOffline()` only reads env vars for `LOCAL_TEST_TENANT`. For dynamic tenant IDs, the smoke test runner must register secrets programmatically. This requires a small addition to `SecretManager.ts`:

```ts
// New method on TenantSecretsManager
static initializeWithSecrets(tenantID: string, secrets: TenantSecrets): void {
  TenantSecretsManager.tenantSecretManagers[tenantID] = new TenantSecretsManager(tenantID, secrets, {})
}
```

The runner constructs connection strings from the known Docker container credentials:

```ts
const secrets = {
  GL_CONNECTION_STRING: `postgresql://gl:local_pw_vZkpT2v6t4KZgbHc@localhost:8882/smoke_ramp_cc`,
  LAKEHOUSE_CONNECTION_STRING: `postgresql://gl:local_pw_vZkpT2v6t4KZgbHc@localhost:8883/smoke_ramp_cc`,
  LAKEHOUSE_READER_CH_USER: 'default',
  LAKEHOUSE_READER_CH_PASSWORD: '',
  LAKEHOUSE_WRITER_CH_USER: 'default',
  LAKEHOUSE_WRITER_CH_PASSWORD: '',
  // ... other optional secrets as null
}
TenantSecretsManager.initializeWithSecrets('smoke_ramp_cc', secrets)
```

---

## File Structure

```
workspaces/backend/
├── smoke-scenarios/
│   └── ramp-credit-cards/             # First scenario
│       ├── scenario.yaml              # Phase sequence
│       ├── seed/
│       │   └── ramp-batch-1.json      # Seed data (Ramp API response shape)
│       └── expected/
│           └── after-batch-1.json     # Expected core_lines assertions
└── src/
    └── smoke-test/
        ├── main.ts                    # CLI entry point
        ├── seed-fetcher.ts            # SeedFileFetcher implements IObjectFetcher
        ├── provision.ts               # Creates PG databases, CH databases, registers secrets
        ├── ch-template.ts             # Templatized ClickHouse setup compiler
        ├── types.ts                   # Shared types
        └── phases/
            ├── setup.ts               # NTL setup + sync-in config + CC subledger
            ├── ingest.ts              # Seed data -> ClickHouse
            ├── transform.ts           # SQLMesh subprocess
            ├── queue.ts               # Canonical source + sink
            └── assert.ts              # core_lines assertions
```

---

## Phase Implementations

### Tenant Provisioner (runs once before phases)

**File:** `workspaces/backend/src/smoke-test/provision.ts`

Creates all infrastructure for a new smoke test tenant. Idempotent — safe to re-run.

#### Singleton Initialization

The runner must initialize the global singletons in this exact order before any tenant operations:

1. `GlobalEnv.initializeOffline({ ignoreRequiredSecrets: true })` — populates global env (CLICKHOUSE_URL, IS_LOCAL, etc.). Must be first — many downstream components depend on it.
2. `TenantSecretsManager.initializeWithSecrets(tenantID, secrets)` — registers secrets for the smoke tenant.
3. `Databases.initialize(log, tenantID, { withDatalake: true })` — creates PG pools for both GL and data-lake databases, auto-runs Drizzle migrations for all schemas (accounting, config, canonical queue, attribute tagging, VCOAs).

All three are singletons with double-init guards. `GlobalEnv` is called once for the process. `TenantSecretsManager` and `Databases` are called once per tenant.

#### Postgres (fdp_db on port 8882)

```sql
CREATE DATABASE smoke_ramp_cc;
-- Drizzle migrations auto-run when Databases.initialize() detects missing schemas
```

#### Postgres (db_lake on port 8883)

```sql
CREATE DATABASE smoke_ramp_cc;
-- Data-lake migrations run automatically
```

#### ClickHouse — Templatized Setup

The existing `clickhouse-setup.sql` creates all ClickHouse infrastructure for the `local` tenant: databases, tables, PostgreSQL engine databases (bridging PG data into CH), and `_replicated_gl`/`_replicated_control` facade databases with views that simulate PeerDB replication. Smoke tests need the same infrastructure per tenant.

**Approach:** Templatize `clickhouse-setup.sql` with three variables:

| Variable | `local` tenant | `smoke_ramp_cc` tenant |
|----------|---------------|----------------------|
| `TENANT_ID` | `local` | `smoke_ramp_cc` |
| `GL_PG_DATABASE` | `gl` | `smoke_ramp_cc` |
| `LAKE_PG_DATABASE` | `gl_lake` | `smoke_ramp_cc` |

The template produces DDL that:

1. **Creates tenant-scoped databases:** `{TENANT_ID}_source`, `{TENANT_ID}_accounting`, `{TENANT_ID}_attributes`, `{TENANT_ID}_reporting`
2. **Creates tables:** `snapshots`, `commits` in `_accounting`; `attribute_tag_events` in `_attributes`; `virtualized_account_lines` in `_reporting`
3. **Creates PostgreSQL engine databases** pointing at the tenant's PG databases:
   - `{TENANT_ID}__gl_accounting` → `PostgreSQL('fdp_db:5432', '{GL_PG_DATABASE}', 'gl', '...', 'accounting')`
   - `{TENANT_ID}__gl_data_lineage` → `PostgreSQL('fdp_db:5432', '{GL_PG_DATABASE}', 'gl', '...', 'data_lineage')`
   - `{TENANT_ID}__gl_config` → `PostgreSQL('fdp_db:5432', '{GL_PG_DATABASE}', 'gl', '...', 'config')`
   - `{TENANT_ID}__gl_billing` → `PostgreSQL('fdp_db:5432', '{GL_PG_DATABASE}', 'gl', '...', 'billing')`
   - `{TENANT_ID}__control_attributes` → `PostgreSQL('db_lake:5432', '{LAKE_PG_DATABASE}', 'gl', '...', 'attributes')`
   - `{TENANT_ID}__control_vcoas` → `PostgreSQL('db_lake:5432', '{LAKE_PG_DATABASE}', 'gl', '...', 'vcoas')`
4. **Creates facade databases** with views adding `_peerdb_version = 0`:
   - `{TENANT_ID}_replicated_gl` — views over `{TENANT_ID}__gl_*` databases (accounting, data_lineage, config, billing tables)
   - `{TENANT_ID}_replicated_control` — views over `{TENANT_ID}__control_*` databases (attributes, vcoas tables)

**Why this matters:** The replicated facade databases are required for two reasons:

1. **SQLMesh source discovery:** `tenant_config.py` reads `{tenantID}_replicated_gl.config__syncs_in` to discover which sources are active for a tenant. Without this, SQLMesh can't determine which source-specific models to enable.
2. **VCOA queries:** `VcoaQueryBuilder` joins `{tenantID}_replicated_gl.accounting__core_lines` and `data_lineage__canonical_roots`.

Without the replicated facade databases, both SQLMesh configuration and VCOA operations will fail.

**Single source of truth:** The compiled output for `local` is byte-identical to today's `clickhouse-setup.sql`. When a new replicated view or table is added to the template, smoke tests automatically get it — no drift risk. The naming convention `{TENANT_ID}__gl_accounting` (double underscore) keeps per-tenant PostgreSQL engine databases collision-free and greppable.

**Implementation:** Simple string replacement (`envsubst` or TypeScript `replaceAll`). The template is the source file; a build or runtime step compiles it per tenant.

The `_source` database tables (e.g., `ramp__transactions`) are created on-demand by `LakehouseObjectWriter.createObjectTable()` during ingestion — no template entry needed.

#### Secrets and Databases

**Secrets:** Register via `TenantSecretsManager.initializeWithSecrets()`.

**`Databases.initialize()`:** Call with the tenant ID. Auto-detects missing schemas and runs Drizzle migrations.

---

### Phase: `setup`

**File:** `workspaces/backend/src/smoke-test/phases/setup.ts`

**What it does:**

1. Run NTL `init acme` via `ScenarioScriptRunner.runNtlString()` — creates entity, chart of accounts, ALL module configs (spend, revenue, payroll, etc.), ALL subledger blueprints.
2. Insert sync-in config for Ramp (`SyncInKey.Ramp_v1`, `active: true`).
3. Initialize Ramp accounting via `startRampV1SyncIn` — creates CC liability account + CC subledger, sets `credit_card_liability_account_id` in sync-in config data.
4. Enable `auto_advance_credit_card_transactions` in spend module config (init-acme sets this to `false`).

**Sync-in config seeding is critical.** The NTL setup writes to PG's `config.sync_in_configs` table (e.g., `key: 'ramp_v1', active: true`). The templatized ClickHouse setup creates a replicated facade view `{tenantID}_replicated_gl.config__syncs_in` that reads this table through the PostgreSQL engine bridge (`gl_config.sync_in_configs`). SQLMesh's `tenant_config.py` queries this view to discover active sources via the `FETCH_KEY_TO_SOURCE` mapping (`ramp_v1` → `ramp`, `hubspot_v1` → `hubspot`, etc.) — so sync-in config must exist **before** the `transform` phase.

**Returns:** `{ entityID, ccLiabilityAccountID }` for use in assertions.

**Reuses existing code:**

- `ScenarioScriptRunner` from `src/sim/script-runner.ts`
- `startRampV1SyncIn` from `src/start/tenant/syncs-in/ramp-v1.ts`
- DB stores accessed via `DBClient(tenantID)`

---

### Phase: `ingest`

**File:** `workspaces/backend/src/smoke-test/phases/ingest.ts`

**Input JSON shape** (must match `DataLakeObjectIn`):

```json
{
  "source": "ramp",
  "object_type": "transactions",
  "objects": [
    {
      "external_id": "txn_001",
      "created_at": "2025-01-15T10:00:00Z",
      "modified_at": "2025-01-15T10:00:00Z",
      "data": {
        "original_transaction_amount": { "amount": -5000, "currency_code": "USD" },
        "functional_currency_amount": { "amount": -5000, "currency_code": "USD" },
        "state": "CLEARED",
        "accounting_date": "2025-01-15",
        "memo": "Office Supplies",
        "merchant_name": "Staples"
      }
    }
  ]
}
```

The `data` field must match what the SQLMesh int model extracts. The Ramp transactions model at `workspaces/data-lakehouse/models/accounting/int/ramp/transactions.sql` extracts these paths:

| JSON path in `data` | SQLMesh column |
|---|---|
| `original_transaction_amount.amount` | `og_amount` |
| `original_transaction_amount.currency_code` | `og_currency` |
| `functional_currency_amount.amount` | `functional_amount` |
| `functional_currency_amount.currency_code` | `functional_currency` |
| `state` | `state` (mapped: CLEARED/PENDING/DECLINED/ERROR) |
| `settlement_date` | `settlement_date` |
| `accounting_date` | `accounting_date` |
| `memo` | part of `memo` (CONCAT_WS with merchant_name, etc.) |
| `merchant_name` | part of `memo` |

**What it does:**

1. Create a `SeedFileFetcher` with the seed JSON.
2. Create a `LakehouseObjectWriter` pointing at Docker ClickHouse.
3. Use `NoopAttributeTagger.init()` (no attributes in first deliverable).
4. Create a `DataLakeObjectSyncer` with the tagger.
5. `syncer.ensureTablesExist()` → creates `{tenant}_source.ramp__transactions` + staging table.
6. Loop `syncer.fetchBatch(cursor)` until `!cursor.hasMore`.
7. `tagger.commit()` (noop).
8. `syncer.commit()` → promotes staging to live table.
9. **Write watermark:** If `cursor.latestWatermark` exists, call `controlStore.insertSyncWatermark(cursor.latestWatermark)`. This mirrors the Inngest workflow at `extract-load.ts:208-214` and enables multi-batch scenarios — a subsequent `ingest` phase for the same source/objectType will only pick up records newer than the watermark.

**SeedFileFetcher** implements `IObjectFetcher<DataLakeObjectIn>`:

```ts
class SeedFileFetcher implements IObjectFetcher<DataLakeObjectIn> {
  // Reads JSON seed file, returns all records in a single page
  // fetchPage() returns the full dataset on first call, empty on subsequent calls
  // Parses ISO date strings into Temporal.Instant for created_at/modified_at
}
```

**Reuses existing code:**

- `DataLakeObjectSyncer` from `src/data-lake/data-ingestion/data-lake-object-syncer.ts`
- `LakehouseObjectWriter` from `src/data-lake/query-clients/lakehouse-writer/object-writer.ts`
- `NoopAttributeTagger` from `src/data-lake/attribute-tagging/attribute-tagger.ts`
- `DataLakeControlStore` from `src/db/client/lake/data-lake/control-store.ts` (for watermark writes)

---

### Phase: `transform`

**File:** `workspaces/backend/src/smoke-test/phases/transform.ts`

Shell out to Python:

```bash
cd workspaces/data-lakehouse
uv run sqlmesh plan --auto-apply --no-prompts
uv run sqlmesh run --ignore-cron
```

Environment variables:

- `TENANTS=smoke_ramp_cc` — register the smoke tenant.
- `RUN_AS_TENANT=smoke_ramp_cc` — blueprints only compile for this tenant.
- `CLICKHOUSE_HOST=localhost`, `CLICKHOUSE_PORT=8123` — HTTP interface (verify SQLMesh driver uses HTTP, not native on 8888).
- `CLICKHOUSE_SQLMESH_USERNAME=default`, `CLICKHOUSE_SQLMESH_PASSWORD=` — ClickHouse credentials for SQLMesh.
- `LAKEHOUSE_SQLMESH_STATE_DB`, `_USER`, `_PASSWORD`, `_HOST`, `_PORT` — SQLMesh state DB (the `db_lake` Docker container on port 8883).

#### Source Discovery via Replicated Facade

SQLMesh discovers active sources by reading `{tenant_id}_replicated_gl.config__syncs_in` (see `tenant_config.py:48`). This is a view in the replicated facade database that reads through the PostgreSQL engine bridge (`gl_config.sync_in_configs`) to the PG `config.sync_in_configs` table — seeded by the NTL setup phase. The `FETCH_KEY_TO_SOURCE` mapping in `tenant_config.py` converts key values (`ramp_v1`, `hubspot_v1`, etc.) to source names (`ramp`, `hubspot`). This mirrors the production flow where PeerDB replicates the config table and SQLMesh reads it from ClickHouse.

No `USE_DEFAULT_SOURCES` override is used — the smoke test exercises the real config discovery path.

#### Blueprint Filtering: Why Attribute Models Are Skipped

All attribute, reporting, and `replicated_gl` models have `@for_tenant('numeric')` in their blueprint definitions. The blueprint filtering logic in `macros/common/blueprints/blueprints.py:123-134` skips these when the tenant doesn't match:

```python
# _should_create_blueprint():
if tenant.id == LOCAL_TEST_TENANT:
    return run_as_tenant == for_tenant  # only applies when tenant is "local"
return tenant.id == for_tenant          # "smoke_ramp_cc" != "numeric" → False
```

With `TENANTS=smoke_ramp_cc` (no `USE_DEFAULT_SOURCES`), the tenant in `TENANT_TO_SOURCES` is `"smoke_ramp_cc"` — not `"local"`. The `LOCAL_TEST_TENANT` branch is never reached. The model is excluded by the final check: `tenant.id == for_tenant` → `"smoke_ramp_cc" == "numeric"` → `False`.

These models produce empty blueprints and SQLMesh skips them entirely — no plan, no materialization, no references to `_replicated_control` or `_replicated_gl` from model queries. Only the accounting pipeline models (which have no `@for_tenant` or use `@for_source`) generate blueprints.

#### Database References

SQLMesh's blueprint system automatically prefixes all database references with the tenant ID. For `smoke_ramp_cc`:

- Input: `smoke_ramp_cc_source.ramp__transactions`
- Output: `smoke_ramp_cc_accounting.int__ramp__transactions`, `smoke_ramp_cc_accounting.canonical__credit_card_transactions`

Models for disabled sources (e.g., `hubspot` when only `ramp` is active) still generate blueprints but `safe_read_source` returns an empty result set — matching production behavior for tenants without all sources enabled.

---

### Phase: `process_queue`

**File:** `workspaces/backend/src/smoke-test/phases/queue.ts`

Both `CanonicalQueueSource` and `CanonicalQueueSink` extend `TenantScopedAdjustableRepeater`. The actual work lives in `.run(log)`, which is `protected`. Thin test subclasses expose it:

```ts
class TestSpendSource extends SpendCanonicalSourceJob {
  async runOnce(log: Observability) { return this.run(log) }
}

class TestSpendSink extends SpendCanonicalSinkJob {
  async runOnce(log: Observability) { return this.run(log) }
}
```

**Constructor note:** The production `.init()` factory methods call `.start()` which kicks off the polling loop — unsuitable for one-shot test execution. The test subclasses must construct via `new` (calling `super()` through the `protected constructor`) to avoid starting the repeater. This bypasses `.init()` entirely, so the subclass constructor must wire up the same dependencies:

- **Source** constructor: `(log, tenantID, moduleName, clientID, objectsTypesEnabled, jobID?)`
  - For Spend: `moduleName = 'spend'`, `clientID = LakehouseClientID.SPEND_SVC`, `objectsTypesEnabled = { bills: true, credit_card_payments: true, credit_card_transactions: true, reimbursements: true }`
- **Sink** constructor: `(log, tenantID, accounting, lakehouse, handlersConfig, jobID?)`
  - Requires pre-constructed `AccountingStore` and `LakehouseClient` instances, plus the `SPEND_HANDLERS` config

**Source step** (ClickHouse canonical → PG queue):

1. Creates a `LakehouseClient` using the tenant's registered secrets.
2. `this.run(log)` iterates over enabled object types and calls the internal `enqueueObjects()` (private static) which loops `getBatch()` → `enqueueMany()` → `commit()` until empty.

**Sink step** (PG queue → accounting handlers):

1. `SnapshotCache.populate(log, objectType, lakehouse, canonical)` — static factory method that returns a new `SnapshotCache` instance. Fetches all unprocessed queue entries via `canonical.queue(objectType).getUnprocessedVersionEids()`, then batch-fetches their snapshots from ClickHouse. Fine for small smoke test datasets, but logs a warning at >= 50,000 items.
2. `fetchAndStartN(batchSize)` — claims queue entries via `FOR UPDATE SKIP LOCKED`.
3. `processCanonicalObject()` for each item — validates against ArkType schema, dispatches to `handler.onCreate()` / `onUpdate()` / `onDelete()`.
4. Loops until queue is drained.

**Idempotent when queue is empty** — calling `process_queue` with nothing to process is a no-op, not an error.

**What this tests:** The full production code path from ClickHouse canonical tables through to `core_lines` in Postgres — snapshot validation, version ordering, handler dispatch, transaction boundaries, error handling. Zero reimplementation.

---

### Phase: `assert`

**File:** `workspaces/backend/src/smoke-test/phases/assert.ts`

**Input JSON shape:**

```json
{
  "core_lines": {
    "line_count": {
      "expected": 4,
      "description": "2 transactions x 2 lines each"
    },
    "account_balances": [
      {
        "account_ref": "cc_liability",
        "expected_net_amount": 10000,
        "description": "CC liability credits: 5000 + 5000 = 10000 (cents)"
      },
      {
        "account_ref": "expense",
        "expected_net_amount": -10000,
        "description": "Expense debits: -5000 + -5000 = -10000 (cents)"
      }
    ]
  }
}
```

**Assertion target:**

| Target | Data source | What it verifies |
|--------|-------------|-----------------|
| `core_lines` | Postgres `accounting.core_lines` | Account balances and line counts — the accounting engine produced correct journal entries |

The `account_ref` field maps to logical names resolved during the setup phase. The runner maintains a mapping from logical names to actual IDs:

- `"expense"` → resolved via `ChartOfAccounts.getExpense().id`
- `"cc_liability"` → the CC liability account ID from setup (in `SetupResult`)

**Debugging after failure:** Since databases persist, a developer can connect directly:

```bash
# Inspect Postgres accounting data
psql -h localhost -p 8882 -U gl -d smoke_ramp_cc
SELECT * FROM accounting.core_lines;

# Inspect ClickHouse
# http://localhost:8123/play
SELECT * FROM smoke_ramp_cc_source.ramp__transactions;
SELECT * FROM smoke_ramp_cc_accounting.canonical__credit_card_transactions;
```

---

## [FUTURE MAYBE] Test Runner and CLI

**File:** `workspaces/backend/src/smoke-test/main.ts`

1. Pre-flight: verify Docker services are reachable (ClickHouse `http://localhost:8123/ping`, Postgres `fdp_db` on 8882, `db_lake` on 8883).
2. Find scenarios in `smoke-scenarios/` by looking for `scenario.yaml` files.
3. For each scenario:
   - Parse `scenario.yaml`.
   - Provision tenant (create PG databases + CH databases + register secrets).
   - Execute phases sequentially.
   - Report pass/fail with assertion details.

**CLI:**

```bash
# Run all smoke tests
cd workspaces/backend && pnpm smoke-test

# Run specific scenario
cd workspaces/backend && pnpm smoke-test ramp-credit-cards

# Clean up old smoke test databases
cd workspaces/backend && pnpm smoke-test --clean
```

Add to `workspaces/backend/package.json`:

```json
"smoke-test": "tsx src/smoke-test/main.ts"
```

---

## Required Production Code Changes

One small addition is needed in the secrets module to support dynamic tenant registration:

**File:** `workspaces/backend/src/secrets/SecretManager.ts`

```ts
// Add to TenantSecretsManager class:
static initializeWithSecrets(tenantID: string, secrets: TenantSecrets): void {
  if (TenantSecretsManager.tenantSecretManagers[tenantID] !== undefined) {
    // Already initialized — skip (idempotent for re-runs)
    return
  }
  TenantSecretsManager.tenantSecretManagers[tenantID] = new TenantSecretsManager(tenantID, secrets, {})
}
```

This is the only production code change. Everything else is new code in `src/smoke-test/`.

---

## Key Files Reference

| File | Role |
|------|------|
| `src/data-lake/data-ingestion/data-lake-object-syncer.ts` | `IObjectFetcher` interface + `DataLakeObjectSyncer` class |
| `src/data-lake/data-ingestion/types.ts` | `DataLakeObjectIn` schema (seed data shape) |
| `src/data-lake/data-ingestion/workflows/extract-load.ts` | Inngest EL workflow — reference for tagger/syncer/watermark orchestration |
| `src/data-lake/data-ingestion/workflows/registry.ts` | `ObjectFetcherFactory` type, `sourceIngestionConfigs` |
| `src/data-lake/query-clients/lakehouse-writer/object-writer.ts` | `LakehouseObjectWriter` (writes to ClickHouse) |
| `src/data-lake/attribute-tagging/attribute-tagger.ts` | `NoopAttributeTagger` (noop tagging during ingestion) |
| `src/canonical/CanonicalQueueSource.ts` | Source logic: ClickHouse → PG queue |
| `src/canonical/CanonicalQueueSink.ts` | Sink logic: PG queue → handlers |
| `src/canonical/CanonicalObjectHandler.ts` | `ModuleHandlersConfig`, handler interface |
| `src/canonical/SnapshotCache.ts` | Snapshot cache for canonical objects |
| `src/spend/svc-2/spend-canonical-sink.ts` | `SPEND_HANDLERS` config |
| `src/spend/svc-2/spend-canonical-source.ts` | Spend source job (object types + client ID) |
| `src/accounting/spend/handlers/CreditCardTransactionsHandler.ts` | CC transaction handler |
| `src/accounting/core-transactions/CoreTransactions.ts` | Writes `core_lines` to PostgreSQL |
| `src/secrets/SecretManager.ts` | `TenantSecretsManager` — needs `initializeWithSecrets()` addition |
| `src/sim/script-runner.ts` | `ScenarioScriptRunner` for running NTL setup |
| `src/db/client/index.ts` | `Databases.initialize()` — creates schemas + runs migrations |
| `src/db/client/lake/data-lake/control-store.ts` | `DataLakeControlStore` — watermark reads and writes |
| `workspaces/data-lakehouse/models/accounting/int/ramp/transactions.sql` | SQLMesh int model (defines required seed data shape) |
| `workspaces/data-lakehouse/models/accounting/canonical/credit_card_transactions.sql` | SQLMesh canonical model |
| `workspaces/data-lakehouse/local/scripts/clickhouse-setup.sql` | ClickHouse setup — to be templatized for per-tenant provisioning |
| `workspaces/data-lakehouse/config.py` | SQLMesh configuration |
| `workspaces/data-lakehouse/tenant_config.py` | `TENANT_TO_SOURCES` — reads `config__syncs_in` from replicated facade to discover active sources |
| `workspaces/data-lakehouse/macros/common/blueprints/blueprints.py` | Blueprint filtering — `@for_tenant` logic that excludes attribute/reporting models |

---

## Potential Challenges & Mitigations

| Challenge | Mitigation |
|-----------|------------|
| **ClickHouse setup for dynamic tenants** | Templatize `clickhouse-setup.sql` with `TENANT_ID`, `GL_PG_DATABASE`, `LAKE_PG_DATABASE` variables. Produces all databases, tables, PostgreSQL engine databases, and replicated facade views per tenant. Compiled output for `local` is byte-identical to today's script |
| **Replicated facade databases** | `{tenantID}_replicated_gl` and `{tenantID}_replicated_control` are created by the template — required for SQLMesh source discovery (`config__syncs_in`) and VCOA queries |
| **SQLMesh attribute/reporting model exclusion** | All attribute, reporting, and `replicated_gl` models have `@for_tenant('numeric')`. With `RUN_AS_TENANT=smoke_*`, blueprint filtering returns empty — these models are skipped entirely. No references to `_replicated_control` or `_replicated_gl` from model queries |
| **Secret registration for dynamic tenants** | `initializeWithSecrets()` on `TenantSecretsManager` — one small production code addition |
| **GlobalEnv singleton** | Must call `GlobalEnv.initializeOffline()` once before any tenant setup. Many downstream components (CLICKHOUSE_URL, IS_LOCAL) depend on it |
| **SQLMesh state persistence** | Use `--restate-model "*"` to force full reprocessing on re-runs if needed |
| **Watermark advancement for multi-batch** | After `syncer.commit()`, call `controlStore.insertSyncWatermark(cursor.latestWatermark)` — mirrors Inngest workflow. Subsequent ingest phases only pick up newer records |
| **Canonical snapshots for sink** | `LakehouseClient.getBatch()` in the source phase writes snapshots automatically; available for `SnapshotCache.populate()` |
| **Module/sync-in config must exist** | `CreditCardTransactionsHandler.onCreate()` reads `syncInConfig(SyncInKey.Ramp_v1)`. Handled by NTL setup phase |
| **Source/sink repeater lifecycle** | `.init()` factory calls `.start()` which kicks off the polling loop. Test subclasses construct via `new` (protected constructor) to avoid starting the repeater |
| **Database accumulation** | Smoke test databases persist for debugging. `--clean` flag drops all `smoke_*` databases |
| **Port conflicts with dev environment** | Smoke tests reuse the same Docker containers. Tenant isolation prevents conflicts |
| **Deterministic test data** | Seed files are static JSON. Generated IDs (ksuid) differ between runs but assertions use balance checks, not exact row matching |

---

## Prerequisites

Before running smoke tests, the developer must:

1. **Docker services running:** `docker compose --profile lakehouse up -d`
   - `fdp_db` on port 8882 (Postgres — GL databases)
   - `db_lake` on port 8883 (Postgres — data-lake control store + SQLMesh state)
   - ClickHouse on port 8123 (HTTP) / 8888 (native)
   - MinIO on port 9999 (S3 backend for ClickHouse)
2. **Python/SQLMesh environment:** `cd workspaces/data-lakehouse && uv sync`

Note: Unlike regular local dev, smoke tests do **not** require the ClickHouse setup SQL to have been run — the tenant provisioner compiles and executes the templatized setup per tenant.

---

## Verification

1. **Start Docker:** `docker compose --profile lakehouse up -d`
2. **Run the smoke test:** `cd workspaces/backend && pnpm smoke-test`
3. **Expected output:**
   ```
   Smoke Test: ramp-credit-cards (tenant: smoke_ramp_cc)
   -------------------------------------------------------
   [provision] OK  Created PG databases, CH databases (source, accounting, attributes, reporting, replicated_gl, replicated_control)
   [setup]     OK  Entity + accounts created via NTL, sync-in config seeded
   [ingest]    OK  2 records written to smoke_ramp_cc_source.ramp__transactions
   [transform] OK  SQLMesh plan + run completed
   [queue]     OK  2 canonical objects enqueued and processed
   [assert]    OK  3/3 assertions passed (1 line count, 2 balances)

   PASSED: ramp-credit-cards

   Debug databases left in place:
     psql -h localhost -p 8882 -U gl -d smoke_ramp_cc
     http://localhost:8123/play → smoke_ramp_cc_{source,accounting}
   ```
4. **Debugging a failure:** Connect to the scenario's databases directly to inspect state at the point of failure.

---

## Fast Follow: Attributes & VCOAs

The first deliverable exercises the core pipeline: ingestion → SQLMesh → canonical queue → handlers → core_lines. Attributes and VCOAs add two additional layers that will be implemented as a fast follow.

### Additional Scenario Files

```
workspaces/backend/smoke-scenarios/
└── ramp-credit-cards/
    ├── setup/
    │   ├── attributes.json    # Attribute definitions + tagging rules
    │   ├── vcoa-v1.json       # VCOA definition + virtual accounts
    │   └── vcoa-v2.json       # Another VCOA (for multi-VCOA scenarios)
    ...
```

### Additional Phases

#### Phase: `setup` — Attribute Extension

The setup phase will be extended to insert attribute definitions and tagging rules into PG:

**Input JSON shape (extended):**

```json
{
  "ntl": "setup.ntl",
  "attributes": [
    {
      "name": "Department",
      "data_type": "department",
      "rules": [
        {
          "source": "ramp_v1",
          "object_type": "transaction",
          "selector": "merchant_name == 'AWS'",
          "transformation": "fixed('dept_engineering')",
          "priority": 1
        },
        {
          "source": "ramp_v1",
          "object_type": "transaction",
          "selector": "true",
          "transformation": "fixed('dept_general')",
          "priority": 10
        }
      ]
    }
  ]
}
```

**Additional steps:**
1. Insert attribute definitions into PG (`attributes.attribute_definitions`).
2. Insert tagging rules into PG (`attributes.tagging_rules`).

Attributes and tagging rules must exist in PG **before** ingestion, because the tagger runs during ingestion (matching production behavior).

#### Phase: `ingest` — Attribute Tagger Extension

The ingest phase will conditionally use `NexlAttributeTagger` instead of `NoopAttributeTagger`:

- If attribute definitions + tagging rules exist in PG, call `NexlAttributeTagger.init()` (async — creates a tmp ClickHouse table for staging tags during ingestion).
- Otherwise use `NoopAttributeTagger.init()`.

**Tagger lifecycle note:** `NexlAttributeTagger` has a three-phase lifecycle: `init()` (creates tmp CH table) → `processBatch()` (called by syncer during each batch) → `commit()` (merges and drops tmp table). The `init()` must be called before constructing the syncer. The tagger's `commit()` must be called before the syncer's `commit()` — matching the production ordering in `extract-load.ts:196-206` where tags are committed first to ensure they're available for consumers of the source data.

#### Phase: `create_vcoa`

**File:** `workspaces/backend/src/smoke-test/phases/create-vcoa.ts`

**Input JSON shape:**

```json
{
  "name": "By Department",
  "effective_from": "2025-01-01",
  "accounts": [
    {
      "core_account_ref": "expense",
      "name": "Engineering Expenses",
      "code": "6100-ENG",
      "expression": "department == 'dept_engineering'",
      "priority": 1
    },
    {
      "core_account_ref": "expense",
      "name": "General Expenses",
      "code": "6100-GEN",
      "expression": "true",
      "priority": 10
    }
  ]
}
```

**What it does:**

1. Insert VCOA definition into PG (`vcoas.virtual_charts_of_accounts` + `vcoas.virtual_accounts`).
2. Call `VcoaWriter.createVcoaMaterializedView()` — builds the VCOA query (CASE expression with ASOF JOINs against `attribute_tags`) and creates a ClickHouse MV targeting `virtualized_account_lines`.
3. Check if `core_lines` already exist for the relevant accounts:
   - **If yes (VCOA-after-data):** Call `VcoaWriter.backfillVcoa()` — bulk `INSERT INTO ... SELECT` over existing lines.
   - **If no (VCOA-before-data):** MV is live and will fire automatically when future `core_lines` arrive.

This is the key to testing both VCOA timing flows:

- Place `create_vcoa` **before** `process_queue` → tests the MV-driven path (MV fires on each `core_lines` insert).
- Place `create_vcoa` **after** `process_queue` → tests the backfill path (bulk retroactive bucketing).

**VCOA timing control** enables complex multi-batch scenarios:

```yaml
name: ramp-cc-vcoa-multi-batch
tenant: smoke_ramp_cc_vcoa
description: Tests MV-driven writes, incremental ingestion, and late VCOA backfill

phases:
  - setup:          ./setup/attributes.json

  # VCOA v1 created BEFORE data — MV will fire on future core_lines inserts
  - create_vcoa:    ./setup/vcoa-v1.json

  - ingest:         ./seed/ramp-batch-1.json
  - transform
  - process_queue
  - assert:         ./expected/after-batch-1.json

  # Second batch of data arrives
  - ingest:         ./seed/ramp-batch-2.json
  - transform
  - process_queue

  # VCOA v2 created AFTER data exists — triggers backfill
  - create_vcoa:    ./setup/vcoa-v2.json

  - assert:         ./expected/after-batch-2.json
```

**Dependency on replicated facade databases:** `VcoaQueryBuilder` joins `{tenantID}_replicated_gl.accounting__core_lines` and `{tenantID}_replicated_gl.data_lineage__canonical_roots`. These facade databases must exist in ClickHouse for the tenant — created by the templatized ClickHouse setup during provisioning.

**Reuses existing code:**

- `VcoaWriter` from `src/data-lake/query-clients/lakehouse-writer/vcoa-writer.ts`
- `VcoaQueryBuilder` from `src/data-lake/vcoas/query-builder.ts`

### Additional Assertion Targets

The assert phase will be extended with two more targets:

```json
{
  "attribute_tags": [
    {
      "object_eid": "ramp:txn_001",
      "dimension": "department",
      "expected_value": "dept_engineering"
    }
  ],
  "virtualized_account_lines": [
    {
      "vcoa_name": "By Department",
      "virtual_account_code": "6100-ENG",
      "posting_date": "2025-01-15",
      "expected_amount": "-50.00"
    }
  ]
}
```

| Target | Data source | What it verifies |
|--------|-------------|-----------------|
| `attribute_tags` | ClickHouse `{tenant}_attributes.attribute_tags` view | Source objects got the expected tag values per dimension |
| `virtualized_account_lines` | ClickHouse `{tenant}_reporting.virtualized_account_lines` | Core lines got bucketed into the expected virtual accounts with correct amounts |

### Additional Key Files

| File | Role |
|------|------|
| `src/data-lake/query-clients/lakehouse-writer/vcoa-writer.ts` | `VcoaWriter` (CH MV creation + backfill) |
| `src/data-lake/query-clients/lakehouse-writer/attribute-tag-writer.ts` | `AttributeTagWriter` (CH tag event inserts) |
| `src/data-lake/query-clients/lakehouse-client/attribute-tag-reader.ts` | `AttributeTagReader` (CH tag queries) |
| `src/data-lake/attribute-tagging/attribute-tagger.ts` | `NexlAttributeTagger` (tagging during ingestion) |
| `src/data-lake/vcoas/query-builder.ts` | `VcoaQueryBuilder` (builds VCOA ClickHouse query) |
| `src/db/schema-data-lake/attribute-tagging-schema.ts` | PG schema for attribute definitions + tagging rules |
| `src/db/schema-data-lake/vcoa-schema.ts` | PG schema for VCOA definitions + virtual accounts |
| `workspaces/data-lakehouse/models/attributes/attribute_value_set.sql` | SQLMesh attribute value set |
| `workspaces/data-lakehouse/models/reporting/attribute_tags/tags_base.sql` | SQLMesh attribute tags view |

### Additional Challenges

| Challenge | Mitigation |
|-----------|------------|
| **NexlAttributeTagger lifecycle** | Must call `init()` (creates tmp CH table) before syncer loop, then `tagger.commit()` before `syncer.commit()` — matching production ordering in `extract-load.ts` |
| **Attribute value set seed data** | SQLMesh loads CSV seeds (departments, office_location, etc.) into `attribute_value_set`. Must run `transform` after `setup` for values to be available in CH |
| **VCOA backfill vs MV timing** | `create_vcoa` phase checks if `core_lines` exist and runs backfill if so. Scenario author controls timing via phase ordering |

---

## Future Extensions

**Diff output on assertion failure.** When an assertion fails, the assert phase should show a structured diff between expected and actual values — e.g., expected balance vs actual balance, expected line count vs actual, with colored output. This makes failures immediately diagnosable without needing to manually query the databases.

### Extension: Pluggable Flow Executors (billing/revenue and beyond)

Some data flows don't immediately produce `core_lines` after the canonical queue sink. The billing/revenue flow is the prime example: quotes must be approved, contracts created, and invoices walked through an 8-step state machine before `core_lines` are written.

#### Audit of All core_lines Paths

28 distinct code paths produce `core_lines`. They fall into four patterns:

| Pattern | Description | Examples | Inngest? |
|---------|-------------|----------|----------|
| **Canonical Sink** | Canonical queue sink handler calls `Poster.post()` directly | Spend (bills, CC txns, reimbursements), bank lines, bank matches, payment processor | No |
| **Two-Phase** | Record created first, then explicit post command writes core_lines | Payroll (`create` then `post`), fixed asset creation + daily depreciation, deferred expense creation + daily amortization | No |
| **State Machine** | Multi-step status transitions before core_lines | Invoice processing (8 transitions from `Created` → `handleAccounting()`) | Yes (only flow) |
| **Scheduled Recognition** | Timer-driven job posts entries due as of a date | Daily rev-rec (`DailyRevRecJob`), fixed asset depreciation (`FixedAssetPostingJob`), deferred expense amortization (`DeferredExpensePostingJob`) | No |

**Key finding:** The invoice state machine is the **only** multi-step Inngest-gated flow. Everything else is either synchronous or timer-driven.

The phase model already supports this — add new phase types like `walk_invoices`, `post_payroll`, `recognize_revenue` as needed. Each is just another handler in the runner's dispatch loop. No architectural changes needed.

#### The Billing/Revenue Flow: Quote → core_lines

Full state machine (all functions callable directly without Inngest):

```
Quote created (billing.quotes + billing.quote_pob_lines)
  │
  ▼ Quote.onQuoteApproved(db, log, { quoteID })
  │   → RevenueContract.create()
  │   → accounting.revenue_contracts, pobs, invoices (status: Created)
  │
  ▼ Per invoice — InvoiceProcessing.load(ctx, invoiceID):
  │
  │  invoiceProcessing.handleBeginProcessing()     Created → AwaitingInvoiceDate
  │  invoiceProcessing.handleOnInvoiceDate()        → AwaitingSalesTax
  │  invoiceProcessing.handleSalesTax(tenantID)     → AwaitingDocumentCreation  (no-ops for local tenants)
  │  invoiceProcessing.handleDocument()             → AwaitingReview            (needs SpacesClient stub)
  │  invoiceProcessing.handleReview()               → AwaitingSendToCustomer
  │  invoiceProcessing.handleSendToCustomer()       → AwaitingAutoChargeCustomer (needs email stub)
  │  invoiceProcessing.handleAutoChargeCustomer()   → AwaitingInternalAccounting (no-ops without Stripe)
  │  invoiceProcessing.handleAccounting()           → core_lines written
  │     └→ InvoiceIssuedEvent → RevenuePoster.postConsideration() → Poster.post()
  │     └→ RevenuePoster.postSalesTaxPayable() → Poster.post()
  ▼
  Done (status: AwaitingPayment)
```

**External service dependencies:**

| Service | Step | Handling in Smoke Test |
|---------|------|------------------------|
| Anrok (sales tax) | `handleSalesTax` | Auto-skipped: returns empty result when `tenantID` is not a production tenant |
| SpacesClient (S3/PDF) | `handleDocument` | Needs stub: provide a mock `SpacesClient` that returns a fake URL |
| Email service | `handleSendToCustomer` | Needs stub or skip |
| Stripe | `handleAutoChargeCustomer` | Auto-skipped: no-ops when auto-charge not configured |
| Xero | `handlePushToExternalGL` | Auto-skipped: guarded by `IS_LOCAL=true` |

**Prior art:** `QuoteContractCommand` (NTL path at `src/actions/commands/impl/rev-rec/quotes/quote-contract.ts`) already calls `Quote.create()` + `Quote.onQuoteApproved()` synchronously — proves the pattern works without Inngest.

### Candidate Next Scenarios

- Bank lines (Internal Bank → Bank module)
- Stripe balance transactions (Stripe → Payment Processor module)
- Ramp reimbursements (Ramp → Spend module, reimbursements handler)
- Multi-source: Ramp + Brex credit card transactions in the same scenario
- HubSpot quotes → invoices (billing/revenue flow)
