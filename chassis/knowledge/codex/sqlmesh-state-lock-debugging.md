---
type: codex
description: Diagnostic playbook for SQLMesh plan hangs caused by stale PostgreSQL locks on state tables.
tags:
  - codex
  - inbox
  - data-platform
  - numeric
sources:
  - https://www.postgresql.org/docs/current/view-pg-locks.html
  - https://www.postgresql.org/docs/current/monitoring-stats.html#MONITORING-PG-STAT-ACTIVITY-VIEW
  - https://sqlmesh.readthedocs.io/en/stable/concepts/plans/
related:
  - "[[Quest - Assign NIDs to ingested lakehouse objects]]"
created_at: 2026-02-27
---

## Symptom

`sqlmesh plan` hangs indefinitely. Querying the SQLMesh state tables in PostgreSQL (e.g., `sqlmesh._environments`, `sqlmesh._snapshots`) also hangs. No error messages — just silence.

## Root cause

A previous `sqlmesh` process crashed or was killed without releasing its transaction on the state tables. The connection remains `idle in transaction` in PostgreSQL, holding row-level locks on the `_environments` table. Every subsequent SQLMesh operation queues behind this stale lock.

This commonly happens when:
- A `sqlmesh plan` or `sqlmesh run` is interrupted (Ctrl+C, OOM kill, network drop)
- A long-running SQLMesh operation times out at the application level but the PG connection stays open
- Multiple SQLMesh processes are launched concurrently against the same state store

## Diagnostic steps

### 1. Check for active/stale connections

```sql
SELECT pid, state, query, query_start,
       now() - query_start AS duration
FROM pg_stat_activity
WHERE query LIKE '%sqlmesh%'
  AND state != 'idle'
ORDER BY query_start;
```

Look for connections in `idle in transaction` state with long durations (hours). These are the likely culprits.

### 2. Check the blocked lock graph

```sql
SELECT blocked_locks.pid AS blocked_pid,
       blocking_locks.pid AS blocking_pid,
       blocking_activity.query AS blocking_query
FROM pg_catalog.pg_locks blocked_locks
JOIN pg_catalog.pg_locks blocking_locks
  ON blocking_locks.locktype = blocked_locks.locktype
  AND blocking_locks.database IS NOT DISTINCT FROM blocked_locks.database
  AND blocking_locks.relation IS NOT DISTINCT FROM blocked_locks.relation
  AND blocking_locks.pid != blocked_locks.pid
JOIN pg_catalog.pg_stat_activity blocking_activity
  ON blocking_activity.pid = blocking_locks.pid
WHERE NOT blocked_locks.granted;
```

A large number of blocked locks (we saw 71) confirms a pile-up behind a root blocker.

### 3. Find the root blocker

The root blocker is the PID that blocks others but isn't itself blocked:

```sql
SELECT blocking_locks.pid AS blocking_pid,
       blocking_activity.state,
       blocking_activity.query,
       blocking_activity.query_start,
       now() - blocking_activity.query_start AS duration
FROM pg_catalog.pg_locks blocking_locks
JOIN pg_catalog.pg_stat_activity blocking_activity
  ON blocking_activity.pid = blocking_locks.pid
WHERE blocking_locks.pid NOT IN (
  SELECT blocked_locks.pid
  FROM pg_catalog.pg_locks blocked_locks
  WHERE NOT blocked_locks.granted
)
AND blocking_locks.pid IN (
  SELECT blocking_locks2.pid
  FROM pg_catalog.pg_locks blocked_locks2
  JOIN pg_catalog.pg_locks blocking_locks2
    ON blocking_locks2.locktype = blocked_locks2.locktype
    AND blocking_locks2.relation IS NOT DISTINCT FROM blocked_locks2.relation
    AND blocking_locks2.pid != blocked_locks2.pid
  WHERE NOT blocked_locks2.granted
)
ORDER BY blocking_activity.query_start;
```

## Fix

### Targeted kill

```sql
SELECT pg_terminate_backend(<blocking_pid>);
```

### Nuclear option — kill all SQLMesh connections

```sql
SELECT pg_terminate_backend(pid)
FROM pg_stat_activity
WHERE query LIKE '%sqlmesh%'
  AND pid != pg_backend_pid();
```

### If state is corrupted — clear and replan

After clearing the locks, if SQLMesh is in an inconsistent state (e.g., partially applied plan), the cleanest recovery is to drop the SQLMesh state schema and replan fresh:

```sql
DROP SCHEMA sqlmesh CASCADE;
```

Then run `sqlmesh plan` to rebuild the state from the model definitions. This is safe because the state schema is derived — SQLMesh reconstructs it from the models and the physical tables.

## Prevention

- Avoid running multiple `sqlmesh plan` or `sqlmesh run` processes concurrently against the same state store.
- Consider setting `idle_in_transaction_session_timeout` on the PostgreSQL server to auto-kill stale transactions (e.g., `SET idle_in_transaction_session_timeout = '30min'`).
