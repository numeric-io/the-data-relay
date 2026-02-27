---
type: doc
description: Architecture proposal for decomposing VCoA aggregation into a staged pipeline compiled as SQLMesh models from TypeScript
tags:
  - inbox
project: fdp
created_at: 2026-02-11
---

# VCoA Pipeline Architecture: Compiled SQLMesh Models

## Problem Statement

The current VCoA aggregation system compiles each VCoA definition into a single ClickHouse materialized view. This MV contains:

- A dynamically-built `CASE WHEN` expression mapping lines to virtual accounts
- One ASOF LEFT JOIN per referenced attribute definition (to resolve tag values at posting time)
- A CTE joining canonical lines to their root objects via `data_lineage__canonical_roots`

This works for simple VCoAs, but the architecture has a scaling problem: **the query grows linearly with the number of referenced attributes, and will grow combinatorially with multi-allocation splits.**

Consider a VCoA that references 5 attributes. The current query has 5 ASOF LEFT JOINs — each scanning `attribute_tags` for a different `attribute_definition_id`. With multi-allocation splits, a single line may fan out into multiple rows (one per allocation bucket), and each row still needs all attribute JOINs resolved. The MV becomes a single monolithic query doing all the work in one pass.

There are two separable problems here:

1. **Pipeline decomposition.** The monolithic query needs to be broken into stages so that expensive JOINs are computed once and reused, and multi-allocation fan-out happens at a well-defined intermediate step.
2. **Pipeline orchestration.** Those stages have dependencies and change at different rates. Something needs to manage recomputation when upstream stages change.

This doc addresses both — first the decomposition, then why the orchestration problem pushes us toward SQLMesh.

## Part 1: Pipeline Decomposition

The monolithic MV query factors naturally into four stages:

```mermaid
flowchart TD
    subgraph "Stage 1: Root Resolution"
        LR["lines_with_roots<br>canonical_lines JOIN canonical_roots"]
    end

    subgraph "Stage 2: Tag Enrichment (per attribute)"
        T1["lines_with_tags__department<br>ASOF JOIN attribute_tags"]
        T2["lines_with_tags__cost_center<br>ASOF JOIN attribute_tags"]
        TN["lines_with_tags__...<br>(one per referenced attribute)"]
    end

    subgraph "Stage 3: Enrichment Merge"
        LE["lines_enriched<br>JOIN all tag models"]
    end

    subgraph "Stage 4: Bucketing"
        BL["bucketed_lines<br>CASE WHEN expression"]
    end

    LR --> T1 & T2 & TN
    T1 & T2 & TN --> LE
    LE --> BL
```

**What each stage does and why it's separate:**

- **Stage 1** (`lines_with_roots`) joins canonical lines to their root objects via `data_lineage__canonical_roots`. This is infrastructure — shared across all VCoAs for a tenant. Materialize once, reuse everywhere.

- **Stage 2** (`lines_with_tags__{attr_id}`) performs one ASOF LEFT JOIN per attribute, resolving the tag value as of the line's posting date. These are per-attribute, not per-VCoA. If 5 VCoAs all reference `department`, there is one `lines_with_tags__department` model. The expensive ASOF JOIN runs once.

- **Stage 3** (`lines_enriched`) is VCoA-specific. It selects only the attributes that particular VCoA references and joins them together. But it reads from pre-materialized tag tables — no ASOF JOINs, just column reads.

- **Stage 4** (`bucketed_lines`) is a pure `CASE WHEN` expression over already-enriched data. No JOINs at all.

**Multi-allocation splits fit naturally into this decomposition.** When an attribute has multiple allocation values (e.g., department split 60% Engineering / 40% Sales):

- Stage 2 produces multiple rows per line — one per allocation value, carrying the allocation percentage as a column.
- Stage 3 preserves the fan-out by joining on `(line_id, attribute_id)`.
- Stage 4 computes fractional amounts: `amount * allocation_pct` per bucket.

Fan-out happens at a well-defined intermediate stage, not inside a monolithic MV query. Each stage is independently debuggable and backfillable.

## Part 2: Why the Orchestration Problem Leads to SQLMesh

The pipeline decomposition is the structural fix. But stages have dependencies, and those dependencies need management. The question is: how much management?

**Change frequency drives the answer.** The four stages change at different rates:

| Layer                  | Change frequency | Pipeline impact                                            |
| ---------------------- | ---------------- | ---------------------------------------------------------- |
| Attribute definitions  | Frequent         | Recompute Stage 2 (tag enrichment) → cascade to Stage 3, 4 |
| Multi-allocation rules | Moderate         | Recompute Stage 2 fan-out → cascade to Stage 3, 4          |
| VCoA definitions       | Infrequent       | Recompute Stage 4 only (bucketing CASE expression)         |

**The common case is upstream churn propagating through the pipeline.** Attribute definitions — the most frequently changing input — sit at Stage 2. Every attribute change cascades through Stage 3 and Stage 4 for every VCoA that references that attribute. This means the orchestration layer must:

- **Track dependencies** — know which downstream stages depend on a changed attribute.
- **Scope backfills** — reprocess only the affected date ranges, not the entire table.
- **Handle cascades** — when Stage 2 is recomputed, automatically trigger Stage 3 and Stage 4 recomputation for affected VCoAs.
- **Manage incremental updates** — process new data through the pipeline without full-table rescans.

Building this manually in TypeScript/Inngest means writing dependency resolution, date-range-scoped backfill, cascade propagation, and incremental watermarking. This is SQLMesh's core value proposition — DAG-aware execution with incremental processing and automatic backfill on model changes.

**Why not just use intermediate ClickHouse MVs?** A chain of MVs (Stage 1 MV → Stage 2 MVs → Stage 3 MV → Stage 4 MV) gets the decomposition benefits without involving SQLMesh. But MVs don't backfill — they only process new inserts. When an attribute definition changes and you need to reprocess historical data through Stage 2, you need an out-of-band backfill mechanism. With frequent attribute changes, that backfill machinery becomes a permanent operational concern, not a one-off script. You end up building the cascade/backfill logic anyway — i.e., reinventing SQLMesh.

## Part 3: The Proposed Architecture

Keep the compilation in TypeScript where [[Nexl]] lives, but target SQLMesh models instead of materialized views.

Instead of:

```
VCoA Config → TypeScript → ClickHouse MV (monolithic query)
```

We do:

```
VCoA Config → TypeScript → SQLMesh model files → S3 → SQLMesh plan/run
```

### How It Works

**1. TypeScript compiles VCoA definitions into a pipeline of SQLMesh models.**

Where today the query builder produces a single `CREATE MATERIALIZED VIEW` statement, it instead produces a set of `.sql` files conforming to SQLMesh's `MODEL(...)` format:

```
vcoa_{id}/
  ├── lines_with_roots.sql          # Stage 1: join canonical lines to root objects
  ├── lines_with_tags__{attr_id}.sql # Stage 2: one model per attribute, ASOF JOIN
  ├── lines_enriched.sql             # Stage 3: join all tag models together
  └── bucketed_lines.sql             # Stage 4: CASE WHEN bucketing expression
```

Each model declares its dependencies via SQLMesh's `MODEL(...)` block:

```sql
MODEL (
  name @output_db.vcoa__{vcoa_id}__lines_enriched,
  kind INCREMENTAL_BY_TIME_RANGE (time_column posting_date),
  depends_on [
    @output_db.vcoa__{vcoa_id}__lines_with_tags__department,
    @output_db.vcoa__{vcoa_id}__lines_with_tags__cost_center
  ]
);
```

**2. Models are written to S3.**

After compilation, the TypeScript backend uploads the model files to a known S3 prefix:

```
s3://lakehouse-models/vcoa/{tenant_id}/{vcoa_id}/v{version}/
  ├── lines_with_roots.sql
  ├── lines_with_tags__department.sql
  ├── lines_with_tags__cost_center.sql
  ├── lines_enriched.sql
  └── bucketed_lines.sql
```

**3. The SQLMesh stack loads models from S3 via a custom loader.**

SQLMesh supports custom model loaders — subclasses of the `Loader` ABC that override how models are discovered and parsed. The `Config` class accepts a `loader` parameter to register a custom implementation. The existing `DbtLoader` (which loads models from dbt's manifest.json instead of the filesystem) proves the pattern works for non-filesystem sources.

**The challenge:** SQLMesh's internals are more filesystem-coupled than the loader API suggests. `load_sql_based_models()` requires a `Path` argument, parallel model parsing uses process pool forking keyed on file paths, and the model cache tracks file mtimes. A pure "load from S3 in memory" loader would fight these assumptions throughout the framework.

**The recommended approach: a hybrid loader** that subclasses `SqlMeshLoader`, syncs models from S3 to a local staging directory, then delegates to `super()._load_models()` for actual parsing:

```python
class S3ModelLoader(SqlMeshLoader):
    """Loads compiled VCoA models from S3, then delegates to default filesystem loading."""

    def __init__(self, context, path, *, s3_bucket: str, s3_prefix: str, **kwargs):
        self._s3_bucket = s3_bucket
        self._s3_prefix = s3_prefix
        self._staging_dir = path / "models" / "vcoa"  # local staging directory
        self._manifest_etag: str | None = None
        super().__init__(context, path, **kwargs)

    def _load_models(self, macros, jinja_macros, gateway, audits, signals):
        self._sync_from_s3()
        return super()._load_models(macros, jinja_macros, gateway, audits, signals)

    def _sync_from_s3(self):
        """Download compiled models from S3 to local staging directory."""
        # Fetch manifest.json from S3 — contains model listing and content hashes.
        # Compare manifest ETag to cached value — skip sync if unchanged.
        # Download changed/new model files to self._staging_dir.
        # Remove local models not present in manifest (cleanup stale VCoAs).
        ...

    def reload_needed(self) -> bool:
        """Check S3 manifest ETag instead of file mtimes."""
        current_etag = self._fetch_manifest_etag()
        return current_etag != self._manifest_etag
```

Registered in `config.py`:

```python
config = Config(
    loader=S3ModelLoader,
    loader_kwargs={
        "s3_bucket": "lakehouse-models",
        "s3_prefix": "vcoa/",
    },
    ...
)
```

**Why this approach over alternatives:**

- **vs. full custom loader (S3 → memory → Model objects):** The hybrid preserves SQLMesh's default parallel parsing, model caching, and file-path-based internals. No framework assumptions to fight.
- **vs. pre-plan sync script (S3 → local dir, outside SQLMesh):** The hybrid makes S3 a first-class part of the SQLMesh config. Anyone reading `config.py` sees that models come from S3. A pre-plan sync script would leave the S3 dependency as an undocumented precondition in `sqlmesh_client.py`.
- **Staleness checking:** The `reload_needed()` override checks S3 manifest ETags instead of file mtimes, so SQLMesh knows when to re-load without polling the filesystem.
- **Atomicity:** The manifest file on S3 acts as the atomic swap mechanism. TypeScript writes all model files first, then writes the manifest last. The loader only syncs when it sees a new manifest ETag — partial uploads are invisible.

SQLMesh then handles:

- **Dependency resolution** — the DAG is explicit in `MODEL(...)` blocks
- **Incremental processing** — `INCREMENTAL_BY_TIME_RANGE` on `posting_date`
- **Backfill** — when a model changes (attribute definition updated → Stage 2 recompiled → new model uploaded), SQLMesh detects the change and backfills
- **State management** — snapshots, watermarks, audit trail

**4. Shared stages are compiled once, not per-VCoA.**

Stage 1 (`lines_with_roots`) and Stage 2 models (`lines_with_tags__{attr_id}`) are tenant-scoped, not VCoA-scoped. The TypeScript compiler emits them once per tenant. Multiple VCoAs reference the same upstream models:

```
s3://lakehouse-models/{tenant_id}/
  ├── shared/
  │   ├── lines_with_roots.sql
  │   ├── lines_with_tags__department.sql
  │   └── lines_with_tags__cost_center.sql
  ├── vcoa_{id_1}/
  │   ├── lines_enriched.sql        # references shared/lines_with_tags__*
  │   └── bucketed_lines.sql
  └── vcoa_{id_2}/
      ├── lines_enriched.sql
      └── bucketed_lines.sql
```

When an attribute definition changes, only the shared Stage 2 model is recompiled and re-uploaded. SQLMesh detects the change and cascades backfills to all dependent Stage 3 and Stage 4 models.

## Convergence with Enrichment Pipelines

This architecture shares a pattern with the rough design for client-defined enrichment pipelines:

1. **Application code** (TypeScript) compiles tenant-specific logic into SQLMesh models.
2. **Models are externalized** to S3.
3. **SQLMesh executes** them, handling dependencies, incremental processing, and backfills.

The difference is scope — VCoA pipelines compile [[Nexl]] expressions into bucketing queries; enrichment pipelines compile client-defined transformation rules into enrichment queries. Both produce tenant-specific SQLMesh models from application-layer configuration. A shared "compile in TypeScript, execute in SQLMesh" infrastructure could serve both.

## What Changes

| Concern                    | Current (MV-based)                      | Proposed (Compiled SQLMesh)                            |
| -------------------------- | --------------------------------------- | ------------------------------------------------------ |
| **Compilation target**     | ClickHouse MV (single query)            | SQLMesh `.sql` model files (pipeline)                  |
| **Query complexity**       | O(attributes) JOINs in one query        | O(1) JOINs per stage                                   |
| **Shared computation**     | None (each VCoA builds from raw tables) | Shared `lines_with_roots` and per-attribute tag models |
| **Multi-allocation**       | Not supported (would explode query)     | Fan-out at Stage 2, fractional amounts at Stage 4      |
| **Dependency management**  | None (single MV)                        | SQLMesh DAG                                            |
| **Incremental processing** | MV fires on every insert                | SQLMesh `INCREMENTAL_BY_TIME_RANGE`                    |
| **Backfill on change**     | Full table rescan via Inngest workflow  | SQLMesh backfill (date-range scoped, cascade-aware)    |
| **Nexl compilation**       | TypeScript (`query-builder.ts`)         | TypeScript (same code, different output target)        |
| **Execution**              | ClickHouse MV engine                    | SQLMesh scheduler                                      |

## Open Design Decisions

**1. Latency model.** MVs process data on insert (near-realtime). SQLMesh runs on schedule. Who consumes bucketed data downstream, and what latency do they tolerate? This determines whether the trade-off is acceptable or whether a hybrid approach is needed — e.g., a lightweight MV on the final enriched table for near-realtime, with SQLMesh managing the enrichment pipeline upstream.

**2. Compilation trigger.** When does TypeScript compile and upload models? On VCoA publish? On attribute definition change? On a schedule? The S3 manifest pattern (see custom loader above) handles atomicity — the loader only syncs when a new manifest appears. But the question of _when_ to compile remains a design choice with trade-offs between freshness and compute cost.

**3. Blueprint integration.** The existing SQLMesh stack uses blueprints for tenant multiplexing — macros evaluated at plan time that expand one model definition into per-tenant instances. Should compiled VCoA models use the same blueprint pattern (one model template expanded per tenant), or are they standalone per-tenant models? Blueprints add a layer of indirection but keep the model count manageable; standalone models are simpler but proliferate.

**4. Enrichment pipeline convergence scope.** How tightly should we couple VCoA rearchitecture to the enrichment pipeline design? Build the shared "compile-to-S3, execute-in-SQLMesh" infrastructure generically from the start? Or build for VCoA first and generalize when the enrichment pipeline materializes?

## Related

- [[vcoa-architecture]] — current VCoA CRUD system and MV-based write path
- [[attribute-tagging-architecture]] — attribute tagging system that VCoA depends on
