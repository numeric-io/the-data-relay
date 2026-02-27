---
type: quest
description: Build the initial end-to-end smoke test framework for the FDP lakehouse.
status: done
project: "[[Project Crucible - FDP end-to-end testing and production readiness|Project Crucible]]"
operation:
tags:
  - quest
created_at: 2026-02-17
---

Build the initial end-to-end smoke test framework for the FDP lakehouse — exercising the full pipeline from ingestion through SQLMesh transformation, canonical queue processing, accounting handlers, and core_lines output against real infrastructure (Docker ClickHouse + PGLite). Done when a smoke test can run the integrated pipeline and assert correctness at each stage.
