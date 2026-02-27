---
type: quest
description: Enable single smoke test scenarios that ingest from multiple data sources simultaneously.
status: done
project: "[[Project Crucible - FDP end-to-end testing and production readiness|Project Crucible]]"
operation:
tags:
  - quest
  - inbox
created_at: 2026-02-24
---

Enable smoke test scenarios that feed data from multiple sources into the same tenant — e.g., Brex and Ramp transactions flowing together, or Stripe + bank data in the same accounting context. Currently each scenario declares a single `source` and all phases operate against that source. Done when a scenario can declare multiple sources, ingest seed data for each, and assert the combined accounting output.

Also, refactor scenarios into shared _modules_ and support running smoke tests against a specific test _module_