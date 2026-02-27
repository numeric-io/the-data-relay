---
type: project
description: A toy ClickHouse implementation — Rust for the storage layer, Gleam for query planning.
status: todo
mission: "[[Mission - Become a proficient and accomplished systems programmer|Systems programming]]"
operations:
  - "[[Operation Ironclad - learn Rust|Operation Ironclad]]"
  - "[[Operation Luminous - learn Gleam|Operation Luminous]]"
tags:
  - project
created_at: 2026-02-08
---

A toy ClickHouse implementation. Rust handles the low-level storage layer — writing merge parts to disk, compaction, binary formats. Gleam handles query planning and higher-level orchestration.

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
