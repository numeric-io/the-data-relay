---
type: project
description: End-to-end smoke test framework and production readiness work for the Numeric data lakehouse.
status: in-progress
mission: "[[Mission - Build the Numeric data lakehouse|Numeric lakehouse]]"
operations:
  - "[[Operation Steward - overall platform investments|Operation Steward]]"
tags:
  - project
created_at: 2026-02-08
---

End-to-end smoke test framework and production readiness work for the Numeric data lakehouse. Exercises the full pipeline — ingestion → SQLMesh transformation → canonical queue → accounting handlers → core_lines — against real infrastructure (Docker ClickHouse + PGLite). Goal: thorough, iterative testing of the integrated lakehouse before production deploy.

## Related notes

```base
filters:
  and:
    - file.hasLink(this.file)
    - file.folder != "chassis/tracking"
views:
  - type: table
    name: Related
    order:
      - file.name
      - type
      - description
```
