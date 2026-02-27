---
type: quest
description: Harden and improve the smoke test framework — parallelization, logging, error reporting.
status: done
project: "[[Project Crucible - FDP end-to-end testing and production readiness|Project Crucible]]"
operation:
tags:
  - quest
created_at: 2026-02-19
---

Harden and improve the smoke test framework after the initial implementation. Key areas: parallelize scenario execution, improve logging (structured output, phase timing, clearer error reporting), and replace the fragile string-replacement ClickHouse setup scripting with proper templates. Done when the framework runs faster, fails louder, and is easier to extend with new scenarios.

- [x] parallelize independent scenarios (provision + run concurrently, 3-way concurrency limiter)
- [x] add structured logging with phase timing (duration per phase, total wall time)
- [ ] replace `ch-template.ts` string replacement with real ClickHouse template placeholders
- [ ] improve error reporting (surface Inngest function errors, ClickHouse query failures)
