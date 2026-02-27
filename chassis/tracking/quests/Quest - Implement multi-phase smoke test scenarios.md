---
type: quest
description: Support smoke test scenarios with multiple ingest→transform→assert phases in sequence.
status: done
project: "[[Project Crucible - FDP end-to-end testing and production readiness|Project Crucible]]"
operation:
tags:
  - quest
  - inbox
created_at: 2026-02-23
---

Extend the smoke test framework to support scenarios that run multiple phases in sequence — e.g., ingest batch 1, transform, assert, then ingest batch 2, transform, assert again. This enables testing incremental/append behavior, late-arriving data, corrections, and other multi-batch patterns. Done when a scenario manifest can declare a `phases` array and the runner executes each phase end-to-end in order with per-phase seed data and assertions.

Progress:
- [x] `PhaseStep` union type and `phases`-based manifest schema (ArkType)
- [x] Rewrite `main.ts` to walk phases sequentially per scenario
- [x] Per-tenant SQLMesh isolation (dedicated state DB per tenant)
- [x] `updateSeedForTenant` for incremental seed updates between phases
- [x] Multi-phase scenarios working: transfers, reimbursements, bills
- [x] Purchase-then-refund scenario (skipped — blocked on `delegate-link.ts` `.absolute()` bug)
- [x] README updated with phases-based format documentation
- [x] `max_locks_per_transaction=256` in docker-compose to support higher parallelism
- [x] Review pass and PR merge (`dupe/project-crucible_multiphase-tests`)
