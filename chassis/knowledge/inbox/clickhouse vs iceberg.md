---
type: draft
description: Architectural tradeoffs between ClickHouse and Apache Iceberg for analytical data platforms, and why Numeric chose ClickHouse.
tags:
  - inbox
  - data-engineering
maps:
links:
created_at: 2026-02-08
---

# ClickHouse vs Iceberg

These are not direct competitors. ClickHouse is a columnar OLAP database (compute + storage tightly coupled). Apache Iceberg is an open table format on object storage that requires a separate compute engine (Spark, Flink, Trino) to query. The real decision is between two architectural postures: **a dedicated OLAP engine** versus **a lakehouse built on open table formats**.

## The Decision

Numeric chose ClickHouse (Cloud) for operational simplicity, accepting the tradeoff of losing native time travel capabilities. The reasoning:

- Small data platform team — can't afford the infrastructure surface area of a lakehouse.
- Primary use case is interactive financial analytics and dashboards, where ClickHouse's sub-second query latency is a hard requirement.
- Data volumes are well within ClickHouse's sweet spot (under 50TB compressed).
- Time travel needs can be addressed at the application layer through [[bitemporal modeling]] patterns rather than requiring it from the storage format.

## Tradeoffs by Dimension

### Time Travel

Iceberg has native, first-class snapshot-based time travel. Every write creates a new snapshot; you can query any historical state by snapshot ID or timestamp. This is invaluable for audit and compliance — reproduce the exact state of financial data at any prior reporting date.

ClickHouse has no built-in time travel. Once a merge occurs in ReplacingMergeTree, previous row versions are discarded. You can approximate versioning with explicit version columns and append-only patterns, but it's not ergonomic or composable. If "show me the exact state of this table as of last Tuesday at 3pm" is a hard requirement, Iceberg has a structural advantage.

### Operational Simplicity

ClickHouse Cloud is a single service — connection string, SQL, done. Operational overhead is minimal.

Iceberg requires assembling multiple components: object storage, a catalog (Hive Metastore, AWS Glue, Polaris, Nessie — the landscape is [fragmented and contested](https://www.e6data.com/blog/iceberg-catalogs-2025-emerging-catalogs-modern-metadata-management)), a compute engine, and compaction/maintenance jobs. Adobe reported a [hard limit of ~15 transactions per minute](https://quesma.com/blog/apache-iceberg-practical-limitations-2025/) due to optimistic concurrency on metadata swaps.

Managed lakehouse services (Dremio, Tabular/Databricks, AWS S3 Tables) reduce this burden but add a vendor layer on top of the "open" format.

### CDC Replication

**ClickHouse CDC** follows the standard PostgreSQL → Debezium → Kafka → ClickHouse (ReplacingMergeTree) pattern. Well-documented, battle-tested. Data is queryable within seconds. The tradeoff: ReplacingMergeTree's deduplication is eventual — queries needing guaranteed correctness must use `SELECT ... FINAL` (measured at ~30% overhead with `do_not_merge_across_partitions_select_final=1`).

**Iceberg CDC** is harder. No native primary key enforcement means upsert logic must be implemented externally. Streaming CDC creates many small Parquet files, making compaction mandatory. Write concurrency is limited by optimistic locking. [Upsolver](https://www.upsolver.com/blog/cdc-to-iceberg-4-major-challenges-and-how-we-solved-them) documents four major challenges; [RisingWave](https://risingwave.com/blog/postgres-cdc-iceberg-production-lessons/) reports 10-hour fault recovery windows in production.

### Multi-Tenancy

Both support standard patterns (tenant ID column, per-tenant tables, per-tenant databases). Iceberg's compute-storage decoupling gives more flexibility — you can run separate compute clusters per tenant without duplicating data. ClickHouse is simpler to operate but has tighter coupling between tenants sharing a service.

### Financial Reporting

**ClickHouse shines at:** real-time dashboards, sub-second queries on billions of rows, `roundBankers()` for financial precision, time-series analysis with AsOf joins, high-frequency data processing.

**ClickHouse lacks:** native time travel, audit trails (mutations are destructive), point-in-time correctness under CDC without `FINAL`.

**Iceberg shines at:** audit and compliance (snapshot-based time travel), ACID transactions, schema evolution without table rebuilds, reproducible reporting (pin to a snapshot ID).

**Iceberg lacks:** interactive query latency (seconds-to-minutes, not milliseconds), real-time data freshness (visible only after batch commit), simplicity for smaller datasets.

## The Hybrid Pattern

The industry is converging on using both:

```mermaid
flowchart LR
    A[Source DBs] -->|CDC| B[Iceberg]
    B -->|System of record| B
    B -->|Materialized| C[ClickHouse]
    C -->|Dashboards & analytics| C
```

Iceberg as the auditable, versioned system of record. ClickHouse as the fast analytical layer. ClickHouse can read Iceberg tables directly (with a performance penalty), and v25.7 added experimental write support.

## Decision Framework

Choose **ClickHouse** when: interactive analytics, sub-second freshness, small team, moderate data volume, no hard regulatory time-travel requirement.

Choose **Iceberg** when: multiple compute engines, regulatory auditability, petabyte scale, ML/AI workloads, long-term vendor independence.

Choose **both** when: you need auditability AND interactive performance, or different teams have different access patterns.

## Sources

- [ClickHouse CDC from PostgreSQL — Part 1](https://clickhouse.com/blog/clickhouse-postgresql-change-data-capture-cdc-part-1), [Part 2](https://clickhouse.com/blog/clickhouse-postgresql-change-data-capture-cdc-part-2)
- [Apache Iceberg Practical Limitations in 2025](https://quesma.com/blog/apache-iceberg-practical-limitations-2025/)
- [CDC to Iceberg: 4 Major Challenges (Upsolver)](https://www.upsolver.com/blog/cdc-to-iceberg-4-major-challenges-and-how-we-solved-them)
- [Postgres CDC to Iceberg: Production Lessons (RisingWave)](https://risingwave.com/blog/postgres-cdc-iceberg-production-lessons/)
- [ClickHouse Multi-Tenancy Best Practices](https://clickhouse.com/docs/cloud/bestpractices/multi-tenancy)
- [Climbing the Iceberg with ClickHouse](https://clickhouse.com/blog/climbing-the-iceberg-with-clickhouse)
- [Bloomberg Financial Market Analytics with ClickHouse](https://clickhouse.com/blog/nyc-meetup-report-large-scale-financial-market-analytics-with-clickhouse)
- [Iceberg Catalogs 2025](https://www.e6data.com/blog/iceberg-catalogs-2025-emerging-catalogs-modern-metadata-management)
