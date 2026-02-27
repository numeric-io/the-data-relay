---
type: mission
description: Build deep competence in systems-level thinking and low-level programming.
status: todo
tags:
  - mission
created_at: 2026-02-08
---

Build deep competence in systems-level thinking and low-level programming. The concrete path runs through two languages — Rust for performance-critical work and Gleam for application-level glue and query planning — applied to real projects that exercise both.

## Operations

```base
filters:
  and:
    - tags.contains("operation")
    - file.hasLink(this.file)
views:
  - type: table
    name: Operations
    order:
      - file.name
      - status
      - description
```

## Projects

```base
filters:
  and:
    - tags.contains("project")
    - file.hasLink(this.file)
views:
  - type: table
    name: Projects
    order:
      - file.name
      - status
      - description
```
