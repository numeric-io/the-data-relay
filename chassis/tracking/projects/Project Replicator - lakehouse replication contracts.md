---
type: project
description: Codified contracts for replicated data — declare PostgreSQL tables to replicate to the lakehouse with explicit column schemas.
status: todo
mission: "[[Mission - Build the Numeric data lakehouse|Numeric lakehouse]]"
operations:
  - "[[Operation Steward - overall platform investments|Operation Steward]]"
tags:
  - project
created_at: 2026-02-08
---

Design and implement a codified contract for replicated data — a way in code to declare "this PostgreSQL table should be replicated to the lakehouse with this column schema." Turns implicit replication assumptions into explicit, version-controlled definitions.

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
