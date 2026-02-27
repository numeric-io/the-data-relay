---
type: draft
description: Testing patterns for the Numeric data lakehouse — PGLite for Postgres, in-memory ClickHouse, and integration test fixtures.
tags:
  - inbox
  - code-design
maps:
links:
created_at: 2026-02-08
---

# Lakehouse Test Fixture Patterns

The Numeric data lakehouse spans two databases (Postgres and ClickHouse) with data flowing between them via CDC replication. Testing this stack requires fixtures that can simulate both databases in isolation, run fast, and catch real integration bugs. Several sessions were spent building and debugging these fixtures.

## The two-database problem

The lakehouse architecture uses:
- **Postgres** — source of truth for transactional data (managed via Drizzle ORM).
- **ClickHouse** — analytical store for aggregation, materialized views, and query-heavy workloads.

Tests need to exercise both sides. A test that only validates Postgres misses ClickHouse schema drift. A test that only validates ClickHouse misses API-layer bugs. Integration tests must span the boundary.

## PGLite for Postgres tests

[PGLite](https://github.com/electric-sql/pglite) provides an in-process Postgres instance — no Docker, no external server, no port conflicts. Key patterns:

- **Per-test database isolation.** Each test gets a fresh PGLite instance with migrations applied. No test pollution.
- **Drizzle ORM compatibility.** PGLite works with the same Drizzle schema definitions used in production. The test exercises the same ORM layer, not a mock.
- **Fast startup.** PGLite initializes in milliseconds, making it viable for per-test isolation without unacceptable test suite duration.

## In-memory ClickHouse test client

ClickHouse doesn't have a PGLite equivalent — there's no in-process option. The test infrastructure uses an in-memory ClickHouse client that:

- Connects to a real ClickHouse instance (local Docker or CI service).
- Creates isolated test databases with random names to prevent cross-test interference.
- Applies the same schema migrations used in production.

### Pitfalls encountered

- **Circular dependency issues.** The test client initially had circular imports with the main lakehouse client. The fix was structural — reorganizing the module boundaries — not a dynamic import workaround. Root-cause fixes over workarounds.
- **Date handling.** The in-memory client initially tried manual date conversions instead of using ClickHouse's existing date_time_input_format setting. The fix: use the database's own configuration, not application-level patches.
- **CI integration.** The test suite needed the ClickHouse service available in CI. Integration tests are tagged separately so they can be run or excluded depending on the environment.

## The integration test pattern

End-to-end tests that exercise the full pipeline:

```mermaid
flowchart LR
    A[Seed Postgres via Drizzle] --> B[Trigger CDC / replication]
    B --> C[Verify ClickHouse state]
    C --> D[Run analytical query]
    D --> E[Assert results match expected]
```

Key principles:
- **Assert whole payloads.** Compare the entire result structure against an expected literal. Don't assert fields one at a time — that misses unexpected extra or missing fields.
- **Deterministic seeds.** Test data uses fixed, deterministic values. No random data, no timestamps derived from `Date.now()`. Reproducible results on every run.
- **Conservation laws.** Assert records_in == records_out + records_filtered + records_rejected at each pipeline stage.

## Related work

These fixtures support [[Project Replicator - lakehouse replication contracts|Project Replicator]] and the broader [[Mission - Build the Numeric data lakehouse|Numeric lakehouse mission]].
