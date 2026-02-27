---
type: project
description: eReader with disappearing text.
status: todo
mission: "[[Mission - Become a proficient and accomplished systems programmer|Systems programming]]"
operations:
  - "[[Operation Luminous - learn Gleam|Operation Luminous]]"
tags:
  - project
created_at: 2026-02-08
---

eReader with disappearing text.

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
