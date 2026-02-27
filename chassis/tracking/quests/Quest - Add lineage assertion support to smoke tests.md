---
type: quest
description: Add smoke test assertions that verify data lineage links between core_lines/postings and their source objects.
status: todo
project: "[[Project Crucible - FDP end-to-end testing and production readiness|Project Crucible]]"
operation:
tags:
  - quest
  - inbox
created_at: 2026-02-25
---

Add assertion support for verifying the data lineage table in smoke tests. Scenarios should be able to declare expected links between output core_lines/postings and their input source objects (e.g., a payroll CSV row, a Ramp transaction). Done when the `expected.json` schema supports lineage assertions and at least one scenario validates that its core_lines trace back to the correct source records.

**Impl plan:** [[data-lineage-smoke-test-assertions]]
