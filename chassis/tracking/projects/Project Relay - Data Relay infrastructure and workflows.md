---
type: project
description: Building and refining the Data Relay as a working system — skills, conventions, multi-vault architecture, review workflows.
status: in-progress
mission:
operations:
tags:
  - project
created_at: 2026-02-08
---

Building and refining the Data Relay as a working system — skills, conventions, multi-vault architecture, review workflows. Cross-cutting infrastructure that supports all missions.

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
