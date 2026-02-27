---
type: doc
description: Canonical taxonomy of FDP lakehouse subsystems — what each subsystem is, what it owns, and how they relate. Partitioned by failure domain.
tags:
  - inbox
  - numeric
  - data-engineering
project: "[[Project Omega - FDP subsystems framework|Project Omega]]"
created_at: 2026-02-10
---

# FDP Lakehouse Subsystem Taxonomy

## Overview

The FDP dashboard models the platform as composable subsystems — each with typed panel rendering, configurable actions, and status polling. This document defines the canonical taxonomy: what each subsystem is, what it owns, and how it relates to others.

Subsystems are partitioned by **failure domain** — each one answers a distinct "what's broken?" question. This is deliberately different from the glossary's system components (SDIP, ATP, CAE, RTP, RFE), which describe the logical data flow. The glossary is a data flow map; the subsystems are a failure domain map. Both views are correct; they answer different questions.

**References:**
- Glossary: `data-lakehouse/docs/glossary.md`
- Naming conventions: `data-lakehouse/docs/naming_and_folder_structure.md`
- Dashboard design: [[fdp-dashboard-preact-migration]]

## Data Flow

```mermaid
graph TD
    SDIP["Data Inngestion<br>(SDIP)"]
    ATP["Accounting Transformation<br>Pipeline (ATP)"]
    SQLMESH["SQLMesh Transformation<br>System"]
    CLICKPIPES["ClickPipes Replication<br>Subsystem"]
    HARBOR["The Harbor"]
    ATTRVCA["Attribute Tagging<br>& VCoA Framework"]
    RTP["Reporting Transform<br>Pipeline (RTP)"]
    CANONICAL["Canonical Objects<br>Processing"]
    CAE["Core Accounting<br>Engine (CAE)"]
    RFE["Reporting Frontend<br>(RFE)"]

    SDIP -->|"raw source objects"| ATP
    ATP -->|"canonical objects"| HARBOR
    HARBOR -->|"incremental batches"| CANONICAL
    CANONICAL -->|"accounting artifacts"| CAE
    CAE -->|"core lines, postings"| CLICKPIPES
    CLICKPIPES -->|"replicated GL data"| RTP
    ATTRVCA -->|"tags, buckets"| RTP
    RTP -->|"enriched reporting data"| RFE
    SQLMESH -.->|"engine"| ATP
    SQLMESH -.->|"engine"| RTP
    SQLMESH -.->|"engine"| ATTRVCA

    style CAE fill:#444,stroke:#888,color:#ccc
    style RFE fill:#444,stroke:#888,color:#ccc
```

*Grey nodes (CAE, RFE) are outside the lakehouse and core accounting domains.*

## Failure Domain Map

Where the data flow diagram shows "what data goes where," this diagram shows "if X fails, what breaks downstream." Solid arrows are data dependency cascades; dashed arrows are engine/infrastructure cascades.

```mermaid
graph TD
    LINFRA["Lakehouse Infrastructure<br><i>Are components healthy?</i>"]
    SDIP["Data Inngestion<br><i>Are we pulling from sources?</i>"]
    ATP["ATP<br><i>Are canonical objects correct?</i>"]
    SQLMESH["SQLMesh<br><i>Is the engine running?</i>"]
    CLICKPIPES["ClickPipes Replication<br><i>Is GL data in the lakehouse?</i>"]
    HARBOR["The Harbor<br><i>Can consumers read data?</i>"]
    ATTRVCA["Attributes & VCoA<br><i>Is classification correct?</i>"]
    RTP["RTP<br><i>Is reporting data ready?</i>"]
    CANONICAL["Canonical Objects Processing<br><i>Is queue processing healthy?</i>"]
    CINFRA["Core Accounting Infrastructure<br><i>Are core components healthy?</i>"]

    LINFRA -.->|"ClickHouse or PG down"| SDIP
    LINFRA -.->|"ClickHouse or PG down"| ATP
    LINFRA -.->|"ClickHouse or PG down"| HARBOR
    SDIP -->|"stale source data"| ATP
    SQLMESH -.->|"engine failure"| ATP
    SQLMESH -.->|"engine failure"| RTP
    SQLMESH -.->|"engine failure"| ATTRVCA
    ATP -->|"stale canonical objects"| HARBOR
    HARBOR -->|"consumer lag"| CANONICAL
    CLICKPIPES -->|"stale GL data"| RTP
    CLICKPIPES -->|"stale GL data"| ATTRVCA
    ATTRVCA -->|"bad tags or buckets"| RTP
    CINFRA -.->|"GL DB down"| CANONICAL
```

## Lakehouse Subsystems

### 1. Data Inngestion (SDIP)

**Domain:** lakehouse | **Type:** ingestion

The source data ingestion pipeline. Pulls raw objects from external integrations (Ramp, Brex, HubSpot, Stripe, Built, etc.) and dumps them into the `<tenant>_source` database via S3/MinIO.

**Owns:**
- Inngest ELT orchestration (5-minute cron: EL scheduler → EL workflow → source extract → object extract)
- Source fetcher registry and per-source concurrency limits
- Sync watermarks per source (tracked in lakehouse control store)
- Configured sync sources and active/inactive status

**Key code paths:**
- `backend/src/data-lake/data-ingestion/` — workflows, fetchers, FDP subsystem
- Source configs: `backend/src/main.config().syncInConfigs`

**Failure question:** "Are we pulling data from external sources successfully?"

**Failure mode:** Stale source data. Broken API fetcher. Exhausted rate limits. Watermark stuck.

---

### 2. Accounting Transformation Pipeline (ATP)

**Domain:** lakehouse | **Type:** transformation

Takes raw source data from the data lake and transforms it into canonical objects for downstream accounting. Follows a medallion architecture: source → int → canonical.

**Owns:**
- 30 intermediate models across 7 sources (`models/accounting/int/`) — JSON parsing, structuring, source-specific cleaning
- 17 canonical models (`models/accounting/canonical/`) — integration-agnostic unified representations
- Canonical table schemas (`backend/src/data-lake/canonical-tables/`) — ArkType validation at ingestion boundaries
- Output: `<tenant>_accounting.canonical__*` and `<tenant>_accounting.int__*` tables

**Key code paths:**
- `data-lakehouse/models/accounting/` — all SQLMesh models
- `backend/src/data-lake/canonical-tables/registry.ts` — schema validation

**Failure question:** "Is source data being transformed into clean canonical objects?"

**Failure mode:** Stale or malformed canonical objects. Int model breaks on upstream schema change. Missing source data for a new integration.

---

### 3. ClickPipes Replication Subsystem

**Domain:** lakehouse | **Type:** ingestion

CDC replication from the GL PostgreSQL database into ClickHouse. In production, powered by ClickPipes. Locally emulated via direct ClickHouse-to-PG attachment with views mirroring prod naming.

**Owns:**
- Replicated tables: `<tenant>_replicated_<source_db>.<source_schema>__<table_name>` (attributes, attribute_tags, core_lines, postings, departments, etc.)
- External model definitions (`data-lakehouse/external_models/`) — schema contracts for tables SQLMesh doesn't manage
- 2 derived SQLMesh models in `models/replicated_gl/` (core_lines, postings from accounting_raw)
- Local setup script (`data-lakehouse/local/scripts/clickhouse-setup.sql`)

**Key code paths:**
- `data-lakehouse/external_models/*.yaml` — schema YAML
- `data-lakehouse/models/replicated_gl/` — derived models
- `data-lakehouse/local/scripts/clickhouse-setup.sql` — local emulation

**Failure question:** "Is GL data available and fresh in the lakehouse?"

**Failure mode:** Replication lag. Schema drift between PG source and CH replica. Missing tables. Silent data corruption from column type mismatch.

---

### 4. SQLMesh Transformation System

**Domain:** lakehouse | **Type:** processing

The orchestration engine that runs all data transformations. Manages plan/apply lifecycle, model DAG, multi-tenant parameterization, and environment state.

**Owns:**
- SQLMesh configuration (`config.py`, `tenant_config.py`)
- Blueprint system (`macros/common/blueprints/`) — `@make_blueprints()` for tenant parameterization
- 19 common macros (dedupe, eid, incremental, attributes, money, common_columns, etc.)
- Integration-specific macros (`macros/integrations/`)
- Inngest workflows for SQLMesh runs and DDL application (`data-lakehouse/workflows/`)
- State store (PostgreSQL: plan state, model versions, environment management)
- 77 total models across all pipelines

**Key code paths:**
- `data-lakehouse/config.py` — gateways, defaults, linters, notifications
- `data-lakehouse/tenant_config.py` — per-tenant source mapping
- `data-lakehouse/macros/` — all macros
- `data-lakehouse/workflows/` — Inngest orchestration

**Failure question:** "Is the transformation engine healthy and running?"

**Failure mode:** Plan/apply stuck. Models not running. Stale state store. Inngest workflow failure. Macro error breaking all downstream models.

---

### 5. The Harbor

**Domain:** lakehouse | **Type:** processing

The consumption layer providing at-least-once delivery guarantees for reading canonical data. Manages watermarks, commits, and snapshots per consumer client. Named after the LakehouseClient's internal codename.

**Owns:**
- LakehouseClient ("the Harbor") — watermark-based incremental reading, batch commits, snapshot retrieval
- AccountingReader — `queryCanonical()` with auto-snapshotting, `logCommit()`, `getSnapshots()`
- Watermark ordering: `(__transformed_at, __ingested_at, eid)` — handles retransformations
- ClickHouse tables: `snapshots` (eid, version, data JSON, hash), `commits` (eid, version, client_id, batch_id)
- Client IDs: BILLING_SVC, SPEND_SVC, BANK_SVC, PAYMENT_PROCESSOR_MODULE, PAYROLL_MODULE, PLAYGROUND

**Key code paths:**
- `backend/src/data-lake/query-clients/lakehouse-client/client.ts` — LakehouseClient
- `backend/src/data-lake/query-clients/lakehouse-client/accounting-reader.ts` — AccountingReader
- `backend/src/data-lake/query-clients/lakehouse-client/types.ts` — client IDs

**Failure question:** "Can consumers read canonical data reliably?"

**Failure mode:** Consumer lag. Watermark stuck. Snapshot inconsistency (conflicting hashes for same eid:version). Batch throughput degradation.

---

### 6. Attribute Tagging & VCoA Framework

**Domain:** lakehouse | **Type:** processing

The classification and bucketing framework. Attributes are dimensional metadata (department, location, revenue type) assigned to source objects. VCoA uses those attributes to bucket accounting lines into virtual accounts via NEXL expressions.

**Owns — Attributes:**
- Attribute definitions, tagging rules, attribute values (types: Enum, String, Integer, Decimal)
- Tagging modes: rule-based (automatic via selectors) or user-assigned (manual)
- Multi-value weighted allocations (e.g., `department = 50% Engineering, 50% Product`)
- LakehouseAttributeTagWriter
- 15 SQLMesh models: 7 seed, 7 value, 1 aggregator (`attribute_value_set`)

**Owns — VCoA:**
- VCoA query builder — CASE WHEN chains from NEXL selectors over ASOF-joined attribute tags
- VCoA status lifecycle: DRAFT → UNPROCESSED → BACKFILLING → BACKFILL_FAILED / READY
- LakehouseVcoaWriter

**Key code paths:**
- `backend/src/data-lake/attribute-tagging/` — types, rules, writers
- `backend/src/data-lake/vcoas/` — query builder, types, writer
- `data-lakehouse/models/attributes/` — SQLMesh models

**Failure question:** "Is classification data correct and complete?"

**Failure mode:** Untagged objects. Incorrect bucket assignments. VCoA backfill failure. Stale attribute value set. NEXL expression errors.

---

### 7. Reporting Transform Pipeline (RTP)

**Domain:** lakehouse | **Type:** transformation

Enriches core accounting engine outputs (core lines, postings) with source objects, attribute tags, and dimensional data for reporting consumption. The last mile before the reporting frontend.

**Owns:**
- Data lineage: `core_lines_with_roots` — maps core lines to canonical source objects
- Source enrichment: 6 models mapping core line IDs to source payloads (bills, credit card payments/transactions, products, quotes, reimbursements)
- Tagging pipeline: `tags__base` (unnest + join definitions) → `tags__full` (hydrate with entity data)
- `core_lines_with_tags` — attaches hydrated tags to core lines
- `core_lines_final` — VIEW combining all enrichments (not materialized; format evolving)

**Key code paths:**
- `data-lakehouse/models/reporting/` — all 11 SQLMesh models

**Failure question:** "Is reporting data ready for consumption?"

**Failure mode:** Stale reports. Missing source enrichment. Tag hydration failure. core_lines_final diverges from RFE expectations.

---

## Core Accounting Subsystems

### 8. Canonical Objects Processing

**Domain:** core | **Type:** processing

The processing queue that drives core accounting. Consumes canonical objects from The Harbor, creates intermediate accounting artifacts, and produces core transaction lines. Monitors queue health, processing throughput, and failure state.

**Owns:**
- Canonical queue: pending, in-progress, handled, and failed object counts
- Failure tracking: per-object failure details, attempt counts, error logs
- Queue sink handlers: BankCanonicalSink, SpendCanonicalSink, PaymentProcessorCanonicalSink, PayrollCanonicalSink (driven by 10-minute cron)

**Key code paths:**
- `backend/src/canonical/` — CanonicalQueueSink, CanonicalQueueSource, CanonicalObjectHandler
- `backend/src/inngest/` — canonical queue cron jobs

**Failure question:** "Is canonical object processing healthy?"

**Failure mode:** Queue backup. Handler failures. Objects stuck in pending/failed state. Processing throughput degradation.

---

## Infrastructure Subsystems

These are not domain subsystems — they describe the health of shared infrastructure components that multiple subsystems depend on. They answer "is the underlying component healthy?" rather than "is the pipeline working?"

### 9. Lakehouse Infrastructure

**Domain:** lakehouse | **Type:** health

Diagnostics for the shared infrastructure components underpinning the lakehouse subsystems.

**Components:**
- **ClickHouse** — table metadata (database, engine, row counts, byte sizes), grouped by database with view/table counts.
- **Lakehouse Control Store (PostgreSQL)** — the `db_lake` PostgreSQL instance holding watermarks, sync metadata, and SQLMesh state. Schema/table stats grouped by schema.
- **Lakehouse Python.ts Server** — health check for the Python.ts server that runs SQLMesh.
- **MinIO / S3** — object store health and bucket stats. Not yet implemented.
- **Inngest** — workflow engine health and function status. Partially covered by Service Health ping.

**Key code paths:**
- `backend/src/fdp/subsystems/lakehouse-infrastructure.ts`

---

### 10. Core Accounting Infrastructure

**Domain:** core | **Type:** health

Scaffold for the core accounting team's infrastructure diagnostics. Currently surfaces Postgres GL database stats. Additional components to be defined by the core accounting team.

**Components:**
- **Postgres GL DB** — the primary accounting/billing PostgreSQL database. Schema/table stats (row estimates, on-disk sizes).
- *(Further components — subledger health, billing sync status — to be defined by the core accounting team.)*

**Key code paths:**
- `backend/src/fdp/subsystems/core-accounting-infrastructure.ts`

---

## Subsystem Index

| # | Subsystem | Domain | Type | Failure Question |
|---|---|---|---|---|
| 1 | Data Inngestion (SDIP) | lakehouse | ingestion | Are we pulling data from sources? |
| 2 | Accounting Transformation Pipeline | lakehouse | transformation | Are canonical objects correct and fresh? |
| 3 | ClickPipes Replication | lakehouse | ingestion | Is GL data available in the lakehouse? |
| 4 | SQLMesh Transformation System | lakehouse | processing | Is the transformation engine healthy? |
| 5 | The Harbor | lakehouse | processing | Can consumers read canonical data? |
| 6 | Attribute Tagging & VCoA | lakehouse | processing | Is classification data correct? |
| 7 | Reporting Transform Pipeline | lakehouse | transformation | Is reporting data ready? |
| 8 | Canonical Objects Processing | core | processing | Is queue processing healthy? |
| 9 | Lakehouse Infrastructure | lakehouse | health | Are lakehouse components healthy? |
| 10 | Core Accounting Infrastructure | core | health | Are core accounting components healthy? |
