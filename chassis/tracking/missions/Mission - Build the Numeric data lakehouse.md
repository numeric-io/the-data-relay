---
type: mission
description: Build a powerful data lakehouse delivering on the vision of Numeric's financial data platform.
status: in-progress
tags:
  - mission
created_at: 2026-02-08
---

Build a powerful data lakehouse delivering on the vision of Numeric's financial data platform. This means reliable CDC replication, well-defined schemas, and a platform that scales across tenants.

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
