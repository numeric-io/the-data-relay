---
type: project
description:
status: todo
mission:
operations:
tags:
  - project
created_at: {{date:YYYY-MM-DD}}
---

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
