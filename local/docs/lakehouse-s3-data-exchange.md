---
type: doc
description: Systems doc for the bidirectional S3 data exchange pipeline — import/export architecture, ClickHouse integration, cross-account STS flow, Inngest orchestration, tenant config registry.
tags:
  - inbox
  - data-platform
  - clickhouse
project: fdp
created_at: 2026-02-09
---

# Lakehouse S3 Data Exchange

## Overview

The Lakehouse S3 Data Exchange is a **bidirectional data pipeline** that moves structured data between Numeric's analytical store (ClickHouse) and external tenant systems via S3 as a neutral exchange medium. It handles both **import** (tenant S3 inbox → ClickHouse) and **export** (ClickHouse → tenant S3 outbox), with per-tenant isolation of credentials, scheduling, and schema configuration.

The system is orchestrated by **Inngest** durable workflows, uses **ClickHouse's native `s3()` table function** for zero-copy data movement, and supports **cross-account AWS access** via STS role assumption for secure delivery to tenant-owned buckets.

## Architecture

```mermaid
flowchart TB
    subgraph import_path["Import Path"]
        direction TB
        ext_sys["External System<br>(Built, Numeric)"] --> inbox["S3 Inbox Bucket<br>(Numeric-owned)"]
        inbox -->|static IAM keys| ch_s3_read["ClickHouse s3() read"]
        ch_s3_read --> temp["Temp MergeTree table"]
        temp -->|EXCHANGE TABLE<br>or REPLACE PARTITION| live["Live table:<br>{tenant}_source.s3_import__{table}"]
        live --> sqlmesh["SQLMesh transformations"]
        sqlmesh --> canonical["Canonical / reporting tables"]
    end

    subgraph export_path["Export Path"]
        direction TB
        ch_source["ClickHouse source table<br>{\tenant}_replicated_gl"] --> ch_s3_write["INSERT INTO FUNCTION s3(...)"]
        ch_s3_write -->|STS AssumeRole<br> 2 step or static keys| outbox["S3 Outbox Bucket<br>(tenant-owned, cross-account)"]
        outbox --> ext_consumer["External System<br>(Built)"]
    end
```

## Key Design Decisions

**S3 as the exchange medium.** S3 is the shared boundary between Numeric and tenants. No direct database-to-database connections, no APIs to maintain. Each side reads/writes files in agreed-upon formats. This decouples deployment schedules, eliminates uptime dependencies, and provides a natural audit trail (S3 access logs, CloudTrail).

**ClickHouse `s3()` table function for zero-copy I/O.** Rather than downloading S3 files to a service, transforming in memory, and inserting via the client, the system delegates the entire read/transform/write to ClickHouse. Import uses `CREATE TABLE ... AS SELECT ... FROM s3(...)`. Export uses `INSERT INTO FUNCTION s3(...) SELECT * FROM {table}`. This eliminates data serialization overhead and leverages ClickHouse's columnar engine for format conversion (CSV/Parquet/JSON).

**Temp table + atomic swap.** Imports stage into a temp table, then atomically swap into the live table. For full imports: `EXCHANGE TABLES` (atomic rename swap). For partitioned imports: `REPLACE PARTITION` (atomic per-partition). Readers never see partial data. If the import fails mid-flight, the live table is untouched.

**Two credential models.** Imports use static IAM access keys (simple, Numeric controls the inbox bucket). Exports use 2-step STS role assumption (cross-account, tenant controls their outbox bucket). The credential type is a discriminated union — `S3AccessKeyPermissionedConfig | S3AssumeRoleConfig` — so the type system enforces correct handling.

## Components

### Import Pipeline

**Source:** `workspaces/backend/src/data-lake/query-clients/lakehouse-data-exchange/import/`

`LakehouseS3TableImporter` is the core import engine. It extends `BaseClickhouseClient` and targets the `SOURCE` database (`{tenant}_source`).

**Initialization:** `LakehouseS3TableImporter.init()` resolves tenant secrets (ClickHouse writer credentials) and builds an `S3AccessKeyPermissionedConfig` from the inbox bucket secrets. Returns `Result<ILakehouseS3Importer>`.

**Import flow (`importTable`):**

1. Generate a unique session ID (`imp_{uid}`) and derive table names:
   - Live: `s3_import__{tableName}`
   - Temp: `s3_import__{tableName}_tmp_{sessionId}`
2. Delegate to `importFull()` or `importPartitioned()` based on config.
3. Drop the temp table after swap.

**Full import (`importFull`):**

1. `loadDataIntoTempTable()` — `CREATE TABLE ... AS SELECT ... FROM s3(url, key, secret, format)`
2. `createLiveTableFromTemp()` — `CREATE TABLE IF NOT EXISTS ... AS {tempTable}` (schema copy)
3. `EXCHANGE TABLES live AND temp` — atomic swap
4. Drop temp

**Partitioned import (`importPartitioned`):**

1. Same load + create steps, but with `PARTITION BY toYYYYMM({sortKey})`
2. `ALTER TABLE live REPLACE PARTITION '{partition}' FROM temp` for each partition
3. Drop temp

#### Schema Coercion Modes

| Mode | `coerceToDataLakeObjectFormat` | Behavior |
|------|-------------------------------|----------|
| JSON coercion | `true` | All source columns wrapped into a single `data` JSON column via `formatRow('JSONEachRow', *)`. Output conforms to the standard data lake object schema. |
| Schema retention | `false` | Source columns preserved as-is. Only `external_id` and `__ingested_at` are appended. |

#### External ID Strategies

| Strategy | Config | SQL |
|----------|--------|-----|
| Column-based | `externalIdColumn: 'OPPORTUNITY_ID'` | `data."OPPORTUNITY_ID"::String` |
| Hash-based | `generateExternalId: true` | `toString(sipHash64(rowNumberInAllBlocks(), formatRow('JSONEachRow', *)))` |
| Default | neither set | `"id"::String` |

The hash strategy produces a deterministic ID from the row content + row ordinal position, ensuring uniqueness even for duplicate rows while remaining idempotent across re-runs.

#### CSV Header Skipping

For CSVs with metadata lines above the column headers (e.g., report title, generation timestamp), `skipHeaderLines` tells ClickHouse to skip N lines (`input_format_csv_skip_first_lines`). The skipped lines are separately fetched via `fetchHeaderMetadata()` using `LineAsString` format and injected into the `data` JSON as `__metadata`.

### Export Pipeline

**Source:** `workspaces/backend/src/data-lake/query-clients/lakehouse-data-exchange/export/`

`LakehouseS3TableExporter` handles outbound data delivery. It reads from any ClickHouse database (currently `REPLICATED_GL` for Built exports) and writes to the tenant's S3 outbox.

**Initialization:** `LakehouseS3TableExporter.init()` resolves tenant secrets and builds the appropriate `S3Config` based on the credential type (defaults to `assume_role`).

**Export flow (`exportTable`):**

1. Resolve credentials via `resolveCredentials()`.
2. Build a timestamped output filename: `{tableName}-{Temporal.Now.instant()}.{extension}`
3. Execute `INSERT INTO FUNCTION s3(url, key, secret, [sessionToken], format) SELECT * FROM {table}`

#### Cross-Account Credential Resolution

```mermaid
sequenceDiagram
    participant FDP as FDP Export Service
    participant STS1 as STS (lakehouse region)
    participant STS2 as STS (outbox region)
    participant S3 as Tenant S3 Outbox

    FDP->>STS1: AssumeRole(dataExportRoleArn)
    STS1-->>FDP: Temporary credentials A

    FDP->>STS2: AssumeRole(targetRoleArn, ExternalId)<br>using credentials A
    STS2-->>FDP: Temporary credentials B

    FDP->>S3: INSERT INTO FUNCTION s3(...)<br>using credentials B
```

The external ID prevents confused deputy attacks — the tenant's trust policy requires it, so only Numeric's export role (which knows the ID) can assume the tenant's outbox role.

### Workflow Orchestration

**Source:** `workspaces/backend/src/data-lake/data-ingestion/workflows/`

All scheduling and execution is managed by Inngest durable functions.

#### Import Workflows

| Function | ID | Trigger | Behavior |
|----------|-----|---------|----------|
| `createTenantImportScheduler` | `s3-import-scheduler/{tenantID}` | Cron (per-tenant) | Emits one `S3ImportTriggered` event per table in the tenant's config |
| `s3ImportWorkflow` | `s3-import` | `S3ImportTriggered` event | Validates config, initializes importer, calls `importTable()` |

#### Export Workflows

| Function | ID | Trigger | Behavior |
|----------|-----|---------|----------|
| `exportScheduler` | `export-scheduler` | Cron `0 * * * *` (hourly) | Emits `S3ExportTriggered` for Built tenant |
| `s3ExportWorkflow` | `s3-export` | `S3ExportTriggered` event | Initializes exporter, calls `exportTable()` |

**Concurrency control:** Both import and export workflows use Inngest's `singleton` mode with `mode: 'skip'`. Imports key on `event.data.data.tableName`, so concurrent imports of the same table are skipped (not queued). Exports have a global singleton — only one export runs at a time.

### Tenant Configuration Registry

**Source:** `workspaces/backend/src/data-lake/data-ingestion/workflows/s3-imports/`

Each tenant's import schedule is defined as a `TenantImportConfig` and registered in the central `tenantImportConfigs` array. Adding a new tenant requires:

1. Create `{tenant}.ts` with a `TenantImportConfig` object.
2. Import and add to `tenantImportConfigs` in `registry.ts`.

#### Current Registrations

| Tenant | Schedule | Tables | Format | ID Strategy |
|--------|----------|--------|--------|-------------|
| Built | Daily 00:00 UTC | `opportunities`, `opportunity_line_items`, `billable_events` | Parquet | Column-based (`OPPORTUNITY_ID`, etc.) |
| Numeric | Daily 00:00 UTC | `payroll` | CSV | Hash-based (`sipHash64`) |

All currently registered tables use `coerceToDataLakeObjectFormat: true`.

**Local development:** `resolveTenantID()` returns `LOCAL_TEST_TENANT` when `IS_LOCAL=true`, routing all tenant configs to the local test environment.

## Secrets & Credential Management

Secrets are managed via Infisical and accessed through `TenantSecretsManager` (per-tenant) and `GlobalEnv` (global).

### Global Secrets

| Secret | Purpose |
|--------|---------|
| `CLICKHOUSE_URL` | ClickHouse HTTP endpoint |
| `LAKEHOUSE_S3_REGION` | Default AWS region for lakehouse S3 operations |

### Per-Tenant Secrets (Import)

| Secret | Purpose |
|--------|---------|
| `LAKEHOUSE_WRITER_CH_USER` | ClickHouse writer username |
| `LAKEHOUSE_WRITER_CH_PASSWORD` | ClickHouse writer password |
| `LAKEHOUSE_INBOX_S3_BUCKET` | Inbox bucket name (Numeric-owned) |
| `LAKEHOUSE_INBOX_S3_READER_ACCESS_KEY` | IAM access key for reading inbox |
| `LAKEHOUSE_INBOX_S3_READER_SECRET_KEY` | IAM secret key for reading inbox |

### Per-Tenant Secrets (Export — access_key mode)

| Secret | Purpose |
|--------|---------|
| `LAKEHOUSE_OUTBOX_S3_BUCKET` | Outbox bucket name (tenant-owned) |
| `LAKEHOUSE_OUTBOX_S3_REGION` | Outbox bucket region |
| `LAKEHOUSE_OUTBOX_S3_ACCESS_KEY` | Static access key for outbox |
| `LAKEHOUSE_OUTBOX_S3_SECRET_KEY` | Static secret key for outbox |

### Per-Tenant Secrets (Export — assume_role mode)

| Secret | Purpose |
|--------|---------|
| `LAKEHOUSE_OUTBOX_S3_BUCKET` | Outbox bucket name |
| `LAKEHOUSE_OUTBOX_S3_REGION` | Outbox bucket region |
| `LAKEHOUSE_DATA_EXPORT_ROLE_ARN` | Numeric's internal export role ARN |
| `LAKEHOUSE_OUTBOX_TARGET_ROLE_ARN` | Tenant's outbox delivery role ARN |
| `LAKEHOUSE_OUTBOX_EXTERNAL_ID` | External ID for trust policy verification |

## ClickHouse Database Layout

The system uses **tenant-scoped databases** in ClickHouse:

| Database | Purpose |
|----------|---------|
| `{tenant}_source` | Raw imported data from S3 and API syncs |
| `{tenant}_accounting` | Canonical normalized tables (via SQLMesh) |
| `{tenant}_replicated_gl` | General ledger replicated from PostgreSQL (export source) |
| `{tenant}_reporting` | Final reporting/BI layer |
| `{tenant}_attributes` | User-defined attribute dimensions |
| `{tenant}_replicated_control` | Control/config tables |

Imported S3 tables land in `{tenant}_source` with the naming convention `s3_import__{tableName}`. They use `MergeTree` engine, ordered by `(__ingested_at, external_id)`, optionally partitioned by `toYYYYMM(__ingested_at)`.

## Data Lake Object Schema

Tables imported with `coerceToDataLakeObjectFormat: true` conform to this schema:

| Column | Type | Description |
|--------|------|-------------|
| `eid` | `String` | Composite key: `{source}:{external_id}` |
| `external_id` | `String` | Source-specific unique identifier |
| `data` | `JSON` | All source columns as a JSON object |
| `files` | `Nullable(JSON)` | File reference mapping (filename → ref ID) |
| `__created_at` | `DateTime64(3)` | FDP creation timestamp |
| `__modified_at` | `DateTime64(3)` | FDP last modification timestamp |
| `__ingested_at` | `DateTime64(3)` | Pipeline ingestion timestamp |
| `__deleted_at` | `Nullable(DateTime64(3))` | Soft delete marker |
| `__month` | `String` | `YYYYMM` partition key |

## Error Handling

All operations return `Result<T>` from `@numeric-io/result`. The pattern follows the Boundary Rule:

- **At workflow boundaries** (Inngest handlers): `fail()` converts `Result` errors into Inngest exceptions. By default these are retryable; use `{ retryable: false }` for unrecoverable errors (e.g., missing tenant config).
- **Inside domain logic** (importer/exporter classes): errors propagate as `Result` values with `.prefix()` for error context chaining.

Validation is front-loaded: tenant configs, event payloads (via ArkType), and S3 credentials are all validated before any ClickHouse queries execute.

## Local Development

Local development uses **MinIO** as an S3-compatible object store (port 9999) and **ClickHouse** configured with S3-backed storage via MinIO. The `buildS3BaseUrl()` function switches URL format based on `IS_LOCAL`:

| Environment | URL Format |
|-------------|-----------|
| Local | `http://minio:9000/{bucket}` |
| Production | `https://{bucket}.s3.{region}.amazonaws.com` |

## File Index

| Path | Description |
|------|-------------|
| `workspaces/backend/src/data-lake/query-clients/lakehouse-data-exchange/types.ts` | Type definitions: `S3Config`, `LakehouseS3ImportArgs`, format config |
| `workspaces/backend/src/data-lake/query-clients/lakehouse-data-exchange/utils.ts` | S3 URL builders, ClickHouse `s3()` query component builder, partition helpers |
| `workspaces/backend/src/data-lake/query-clients/lakehouse-data-exchange/import/s3-import.ts` | `LakehouseS3TableImporter` — full/partitioned import, temp table staging, schema coercion |
| `workspaces/backend/src/data-lake/query-clients/lakehouse-data-exchange/export/s3-export.ts` | `LakehouseS3TableExporter` — export with STS assume role, credential resolution |
| `workspaces/backend/src/data-lake/data-ingestion/workflows/import.ts` | Inngest import scheduler + workflow |
| `workspaces/backend/src/data-lake/data-ingestion/workflows/export.ts` | Inngest export scheduler + workflow |
| `workspaces/backend/src/data-lake/data-ingestion/workflows/s3-imports/registry.ts` | `TenantImportConfig` type, config registry, tenant ID resolution |
| `workspaces/backend/src/data-lake/data-ingestion/workflows/s3-imports/built.ts` | Built tenant import config (3 Parquet tables) |
| `workspaces/backend/src/data-lake/data-ingestion/workflows/s3-imports/numeric.ts` | Numeric tenant import config (1 CSV table) |
| `workspaces/backend/src/data-lake/data-ingestion/workflows/types.ts` | Event keys, workflow IDs, ArkType payload schemas |
| `workspaces/backend/src/data-lake/data-ingestion/types.ts` | `DataLakeObject` schema, `SyncWatermark`, `SyncCursor` |
