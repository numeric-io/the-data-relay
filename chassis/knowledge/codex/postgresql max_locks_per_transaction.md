---
type: codex
description: PostgreSQL's per-transaction lock limit, why DDL-heavy migrations exhaust it, and how to diagnose and fix it.
tags:
  - codex
  - inbox
  - data-engineering
  - data-platform
sources:
  - "https://www.postgresql.org/docs/17/runtime-config-locks.html"
  - "https://www.cybertec-postgresql.com/en/postgresql-you-might-need-to-increase-max_locks_per_transaction/"
  - "https://pgpedia.info/m/max_locks_per_transaction.html"
related:
  - "[[Project Crucible - FDP end-to-end testing and production readiness|Project Crucible]]"
  - "[[Quest - Implement multi-phase smoke test scenarios]]"
created_at: 2026-02-24
---

## What it controls

`max_locks_per_transaction` sets the average number of object locks available per server process in PostgreSQL's shared lock table. The default is **64**. Each DDL statement (CREATE TABLE, CREATE INDEX, ALTER TABLE, ADD CONSTRAINT) acquires at least one lock on the target object. Row-level locks are unlimited and unaffected by this setting.

The parameter controls the *shared lock table size*, calculated as `max_locks_per_transaction * (max_connections + max_prepared_transactions)`. Individual transactions can exceed the per-transaction average as long as the total table isn't exhausted — but in practice, a single transaction running 60+ DDL statements will hit the limit.

## When you hit it

The error surfaces as:

```
code: "53200"
hint: "You might need to increase \"max_locks_per_transaction\"."
severity: "ERROR"
```

Common triggers:
- **Schema migrations** that create many tables, indexes, and constraints in a single transaction. A typical application schema with 60+ tables will exceed the default 64 on initial setup.
- **Multi-tenant provisioning** where several tenants run migrations concurrently. Each transaction independently accumulates locks against the shared lock table.
- **Partitioned tables** where DDL on a parent acquires locks on all partitions.

## The misdiagnosis trap

The symptom — "database operations fail under parallelism" — naturally leads to investigating connection limits (`max_connections`, pool size). But connection count and lock count are independent resources. You can have 8 connections (well under the default 100) and still exhaust the lock table if each connection runs a DDL-heavy migration. The diagnostic heuristic: if the error code is `53200` (not `53300` which is `too_many_connections`), the bottleneck is locks, not connections.

## Fix

Set via the `postgres` command or `postgresql.conf`. Requires a server restart — cannot be changed at runtime.

```yaml
# docker-compose.yml example
command: ['postgres', '-c', 'max_locks_per_transaction=256']
```

A value of **256** provides 4x headroom over the default and handles schemas with 100+ objects comfortably. The memory cost is modest — each lock slot is ~270 bytes, so going from 64 to 256 with 100 connections adds ~5 MB to shared memory.

## Relationship to other lock settings

| Parameter | Default | Controls |
|-----------|---------|----------|
| `max_locks_per_transaction` | 64 | Object-level locks (tables, indexes) per transaction average |
| `max_pred_locks_per_transaction` | 64 | Predicate locks for serializable isolation |
| `max_connections` | 100 | Total concurrent connections (multiplied with lock settings for table size) |

All three contribute to the shared lock table size. Increasing `max_connections` also increases the lock table, but doesn't help when a single transaction exceeds the per-transaction average.
