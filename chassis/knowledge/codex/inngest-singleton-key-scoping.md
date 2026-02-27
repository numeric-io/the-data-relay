---
type: codex
description: Why Inngest singleton keys must include the tenant dimension in multi-tenant systems, and how silent skip mode makes this failure invisible.
tags:
  - codex
  - inbox
  - data-platform
  - numeric
sources:
  - https://www.inngest.com/docs/guides/singleton
related:
  - "[[Project Crucible - FDP end-to-end testing and production readiness|Project Crucible]]"
  - "[[Quest - Support complex accounting module scenarios in smoke tests]]"
created_at: 2026-02-26
---

## The Problem

Inngest's `singleton` configuration prevents multiple concurrent runs of the same function. You provide a `key` expression and a `mode`:

```typescript
singleton: {
  key: 'event.data.data.tableName',
  mode: 'skip',   // silently drop the new event
}
```

With `mode: 'skip'`, if a function is already running with the same key, new events are silently discarded — no error, no retry, no log entry. The event is just gone.

In a multi-tenant system where the same function handles events for different tenants, keying on just the operation type (e.g., `tableName`) means **one tenant's running function blocks all other tenants** from executing the same operation. Worse, with `skip` mode, the blocked tenants get no signal that their event was dropped.

## The Symptom

We hit this in the `s3ImportWorkflow` function. Two smoke test tenants both uploaded payroll CSVs, firing `S3ImportTriggered` events with `tableName: 'payroll'`. The first tenant's import ran. The second tenant's event was silently skipped. The test timed out polling for data that would never arrive.

The symptom — a polling timeout — doesn't point at the cause. You'd naturally investigate ClickHouse, the S3 bucket, the CSV format, the import query... everything except the Inngest scheduling layer.

## The Fix

Include the tenant dimension in the singleton key:

```typescript
singleton: {
  // Scoped to tenantID + tableName so that concurrent imports for the same
  // table type across different tenants are not silently skipped.
  key: 'event.data.meta.tenantID + "-" + event.data.data.tableName',
  mode: 'skip',
}
```

Now concurrent payroll imports for different tenants run independently. Same-tenant, same-table imports are still deduplicated.

## The Principle

**Every singleton/dedup key in a multi-tenant system must include the tenant dimension.** This applies beyond Inngest — any system with deduplication or concurrency limiting (SQS dedup IDs, idempotency keys, distributed locks) needs tenant scoping unless you intentionally want cross-tenant blocking.

The corollary: `mode: 'skip'` is the dangerous default. At least `mode: 'cancel'` (cancel the running function and start a new one) produces visible behavior. `skip` makes the failure invisible — the event vanishes without a trace.

## Singleton Modes Reference

| Mode | Behavior | Visibility |
|------|----------|------------|
| `skip` | Drop the new event silently | None — event is gone |
| `cancel` | Cancel the running function, start the new one | The cancelled run fails visibly |

When in doubt, prefer `cancel` over `skip` — at least you'll see something in the logs.
