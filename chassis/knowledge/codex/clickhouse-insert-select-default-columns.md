---
type: codex
description: ClickHouse INSERT...SELECT fails with column count mismatch when the target table has DEFAULT columns.
tags:
  - codex
  - inbox
  - clickhouse
  - data-platform
sources:
  - https://clickhouse.com/docs/en/sql-reference/statements/insert-into
related:
  - "[[Quest - Assign NIDs to ingested lakehouse objects]]"
created_at: 2026-02-27
---

## The gotcha

Adding a column with a `DEFAULT` expression to a ClickHouse table breaks existing `INSERT INTO ... SELECT` statements, even though you'd expect the DEFAULT to fill in automatically.

```sql
-- Table with a new DEFAULT column
CREATE TABLE nids__registry (
    nid           UUID,
    source        String,
    object_type   String,
    external_id   String,
    registered_at DateTime64(3) DEFAULT now64(3)  -- newly added
)
ENGINE = ReplacingMergeTree(registered_at)
ORDER BY nid;

-- This FAILS: "Number of columns doesn't match (source: 4 and result: 5)"
INSERT INTO nids__registry
SELECT nid, source, object_type, external_id
FROM stage_table;
```

## Why it happens

ClickHouse's `INSERT INTO table SELECT ...` matches columns **positionally**, not by name. When you omit the column list in the INSERT clause, ClickHouse expects the SELECT to provide values for **every** column in the table, including those with DEFAULT expressions. It does not skip DEFAULT columns — it treats the full column list as the target.

This differs from PostgreSQL, where `INSERT INTO table SELECT ...` without a column list also requires all columns, but where `DEFAULT` can be explicitly used in the VALUES clause.

## The fix

Always use an explicit column list in the INSERT clause:

```sql
-- This WORKS: explicit column list lets DEFAULT fill in for registered_at
INSERT INTO nids__registry (nid, source, object_type, external_id)
SELECT nid, source, object_type, external_id
FROM stage_table;
```

The `registered_at` column is populated by its `DEFAULT now64(3)` expression automatically.

## Rule

Always use explicit column lists in `INSERT INTO ... SELECT` statements when the target table has DEFAULT columns. This is defensive even if the table doesn't have DEFAULT columns today — it protects against future schema additions breaking existing insert paths.

This is especially important in data pipelines where INSERT...SELECT statements may live in application code (TypeScript, Python) far from the DDL that defines the table. Adding a DEFAULT column to the DDL feels safe ("it has a default!") but silently breaks every INSERT...SELECT that doesn't specify columns.
