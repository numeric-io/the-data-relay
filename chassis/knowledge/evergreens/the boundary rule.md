---
type: evergreen
description: Assertions inside domain logic, Results at system boundaries. A design principle for separating programmer errors from operating errors.
tags:
  - codex
  - code-design
sources:
  - https://github.com/tigerbeetle/tigerbeetle/blob/main/docs/TIGER_STYLE.md
  - https://en.wikipedia.org/wiki/Fail-fast
  - https://fsharpforfunandprofit.com/posts/against-railway-oriented-programming/
related:
  - "[[Project Marchhouse - toy ClickHouse implementation|Project Marchhouse]]"
  - "[[Project Replicator - lakehouse replication contracts|Project Replicator]]"
created_at: 2026-02-08
---

# The Boundary Rule

**Assertions inside, Results at boundaries.**

Use `Result<T>` for operating errors at system boundaries — where failure is expected and must be handled. Use `assert` for programmer errors inside domain logic — where invariant violations indicate bugs. The only correct response to corrupt code is to crash.

```
External Input → [Validate with Result] → Internal Processing → [Assert invariants] → Output
```

## The distinction

There are two fundamentally different kinds of errors:

- **Operating errors** are expected. A network request times out. A user submits invalid input. An S3 object doesn't exist. A CDC stream delivers a malformed record. These are part of normal operation. The system must handle them — retry, reject, dead-letter, return an error to the caller. The code is correct; the world is messy.

- **Programmer errors** are unexpected. An internal function receives an argument that should be impossible given the caller's logic. A credit-debit pair doesn't balance. A state machine reaches a state that the design says can't exist. These mean the code itself is wrong. Handling them gracefully is dangerous — it masks the bug and lets the system continue in a corrupt state. The correct response is to crash immediately and loudly.

The boundary rule says: use `Result<T>` for the first kind, `assert` for the second kind. The boundary between them is the boundary between your system and the outside world.

## Where the boundaries are

In a data platform context, the system boundaries are:

- **API handlers.** User input is untrusted. Validate with `Result`, return structured errors.
- **CDC ingestion.** Source database records may have drifted from the expected schema. Validate at ingestion, reject to a dead-letter queue.
- **External API calls.** Third-party services fail. Wrap calls in `Result`, handle timeouts and retries.
- **S3 / file I/O.** Files may not exist, may be corrupt, may have unexpected formats. Parse with `Result`.
- **Tenant configuration.** Tenant-provided config (VCoA rules, Nexl expressions, custom mappings) is external input even though it lives in the database. Validate before use.

Everything inside those boundaries — domain logic, transformation pipelines, aggregation engines, query planning — uses assertions. If credits don't equal debits after an internal transformation, that's not an error to handle, it's a bug to detect.

## The pattern in TypeScript

```typescript
// At the boundary: validate external input, return Result.
function ingestCDCRecord(raw: unknown): Result<CDCRecord> {
    const parsed = expect(isValidSchema(raw), "schema validation failed");
    if (!parsed.ok) return parsed;

    const record = expect(raw.lsn > 0, "LSN must be positive");
    if (!record.ok) return record;

    return Result.ok(transformRecord(parsed.value));
}

// Inside domain logic: assert invariants.
function applyAggregation(entries: JournalEntry[]): AggregatedResult {
    const credits = sumCredits(entries);
    const debits  = sumDebits(entries);

    // Programmer error if these don't balance. Not an operating error —
    // the entries were already validated at the boundary.
    assert(credits.equals(debits), "unbalanced journal entries");

    return computeBalances(entries);
}
```

The `expect()` function converts a condition into a `Result` — it's the boundary-side equivalent of `assert`. Both check a condition, but they disagree on what a failure means:

- `expect` failure → the input is bad, return an error.
- `assert` failure → the code is bad, crash.

## Why not just use Result everywhere?

It's tempting to propagate `Result` through the entire call stack. Railway-oriented programming makes this feel natural. But this conflates two different failure modes and creates problems:

1. **It hides bugs.** If an internal function returns `Err` for a condition that should be impossible, the caller will "handle" it — probably by logging and continuing. The bug survives. An assertion would have caught it immediately.

2. **It complicates signatures.** Every function returns `Result`, every caller must handle it. The error path exists to satisfy the type system, not because it represents a real scenario. This is ceremony, not safety.

3. **It erodes the meaning of errors.** When everything is a `Result`, you can't tell at a glance whether a function might fail due to external conditions or whether it should never fail. The boundary rule makes this visible in the type signature: if it returns `Result`, it touches a boundary. If it doesn't, the invariants are the safety net.

Scott Wlaschin's [critique of railway-oriented programming](https://fsharpforfunandprofit.com/posts/against-railway-oriented-programming/) makes a related point: not every function belongs on the railway. Domain logic should be total — it should always succeed given valid input, and validity should be established at the boundary.

## Pair assertions at the boundary

The [TigerStyle](https://github.com/tigerbeetle/tigerbeetle/blob/main/docs/TIGER_STYLE.md) principle of paired assertions applies at boundaries too. For every property validated on the way in, assert it again on the way out or at the next stage:

```typescript
// Validate at CDC ingestion boundary.
const record = expect(isValidSchema(raw), "schema validation failed");

// Assert the same property before writing to ClickHouse.
// If this fires, the pipeline corrupted the data between ingestion and write.
assert(isValidSchema(record), "schema invariant violated before write");
```

This catches corruption that happens between boundaries — bugs in the transformation logic that silently produce invalid data. The ingestion boundary caught bad input; the write-side assertion catches bad code.

## Applying this to Numeric and marchhouse

For [[Project Replicator - lakehouse replication contracts|Project Replicator]]: the CDC ingestion layer is a boundary. Records from PostgreSQL are external input — validate schema, check LSN ordering, reject malformed records to a dead-letter queue. Once records pass ingestion, the transformation pipeline (SQLMesh models, VCoA aggregation) should assert invariants: row counts in equals row counts out, no null tenant IDs after the join, credits equal debits.

For [[Project Marchhouse - toy ClickHouse implementation|Project Marchhouse]]: the query interface is a boundary. SQL parsing, plan validation, and parameter checking return `Result`. The storage engine internals — merge part ordering, compaction invariants, column encoding — use assertions. If a merge produces parts in the wrong order, that's not recoverable. Crash and investigate.
