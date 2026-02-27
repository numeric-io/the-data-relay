---
type: project
description: A framework for the FDP dev dashboard that models the platform as composable subsystems.
status: done
mission: "[[Mission - Build the Numeric data lakehouse|Numeric lakehouse]]"
operations:
  - "[[Operation Steward - overall platform investments|Operation Steward]]"
tags:
  - project
created_at: 2026-02-08
---

A framework for the FDP (Financial Data Platform) dev dashboard that models the platform as composable subsystems — each with typed panel rendering, configurable actions, and status polling. Built with Preact + htm via CDN (no build step).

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
