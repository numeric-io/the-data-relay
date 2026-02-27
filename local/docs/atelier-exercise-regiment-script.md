---
type: doc
description: Design doc for a script that assembles randomized daily exercise plans from the atelier vault's exercise files, weighted by a configurable level distribution.
tags:
  - inbox
project: atelier
created_at: 2026-02-14
---

# Exercise Regiment Script

## Purpose

A script that assembles a randomized daily exercise plan from the atelier vault's `exercises/` directory, weighted by a configurable distribution across exercise levels. Outputs to both stdout (for immediate reference) and a daily session file in `periodics/dailies/`.

## Directory Layout

```
atelier/
├── configs/
│   └── regiment/
│       └── default.json              # default distribution preset
├── exercises/
│   └── *.md                          # exercise notes (source of truth)
├── meta/
│   ├── exercises.md                  # level registry
│   └── exercise-history.jsonl        # append-only generation log (future spaced repetition)
├── periodics/
│   └── dailies/
│       └── YYYY-MM-DD.md             # generated daily session files
├── scripts/
│   └── regiment.ts                   # main script (Bun)
├── templates/
│   ├── exercise.md                   # exercise note template (existing)
│   └── daily-session.md              # daily session file template
└── Justfile
```

## Config Schema

`configs/regiment/default.json`:

```json
{
  "count": 8,
  "distribution": {
    "1": 0.10,
    "2": 0.10,
    "3": 0.20,
    "4": 0.20,
    "5": 0.15,
    "6": 0.10,
    "7": 0.05,
    "8": 0.05,
    "9": 0.03,
    "10": 0.02
  }
}
```

- **`count`**: Total number of exercises to include in the session.
- **`distribution`**: Relative weights per level. Normalized internally — values don't need to sum to 1, but it's clearer if they do. Levels with weight `0` or omitted are excluded.

Custom presets can be added to `configs/regiment/` (e.g., `configs/regiment/rendering-focus.json`) and passed by name or path.

## Script Behavior

```
scripts/regiment.ts
```

**Runtime**: Bun (single-file, no build step).

**Flow**:

```mermaid
graph TD
    A[Read config] --> B[Discover exercises]
    B --> C[Parse frontmatter per file]
    C --> D[Build pool per level]
    D --> E[Sample exercises by distribution]
    E --> F[Render daily session from template]
    F --> G[Print to stdout]
    F --> H[Write to periodics/dailies/YYYY-MM-DD.md]
    H --> I[Append to exercise-history.jsonl]
```

**Steps**:

1. **Load config.** Check for argument (inline JSON string or file path). If none, read `configs/regiment/default.json`.
2. **Discover exercises.** Glob `exercises/*.md`. Parse YAML frontmatter to extract `exercise_level`. Build a `Map<number, Exercise[]>` pool.
3. **Validate.** Assert every level referenced in the distribution has at least one exercise in the pool. Assert `count` does not exceed total available exercises.
4. **Sample.** For each slot in `count`, pick a level according to the distribution weights, then pick a random exercise from that level's pool (without replacement — no duplicates in a single session).
5. **Render.** Read `templates/daily-session.md`, interpolate the exercise list and date.
6. **Output.** Print rendered plan to stdout. Write to `periodics/dailies/YYYY-MM-DD.md`. If the file already exists, warn and skip (don't overwrite a session that may have notes in it).
7. **Log.** Append a JSON line to `meta/exercise-history.jsonl` recording the date and exercises selected.

## Sampling Algorithm

Weighted random without replacement. For `count` exercises:

1. Normalize distribution weights to probabilities.
2. For each pick: roll against the distribution to select a level. If that level's pool is exhausted, redistribute its weight to remaining levels and re-roll.
3. Pick a random exercise from the selected level's pool. Remove it from the pool.

This ensures the output roughly matches the desired distribution while never repeating an exercise within a session.

## Templates

**`templates/daily-session.md`**:

```markdown
---
tags:
  - inbox
  - daily-session
date: {{date}}
exercises:
{{exercise_list_yaml}}
---

# Daily Session — {{date}}

## Plan

{{exercise_table}}

## Session Notes

<!-- How did it go? What felt good, what was hard? -->

## Examples

<!-- Optional images from today's session. -->
```

Where `{{exercise_table}}` renders as:

```markdown
| # | Exercise | Level |
|---|----------|-------|
| 1 | [[controlled-lines\|Controlled Lines]] | 1 |
| 2 | [[stacking\|Stacking]] | 4 |
| ...
```

And `{{exercise_list_yaml}}` renders as:

```yaml
  - "[[controlled-lines]]"
  - "[[stacking]]"
```

The YAML frontmatter list enables Dataview queries across sessions (e.g., "which exercises have I done this month?").

## History Log Schema

`meta/exercise-history.jsonl` (append-only):

```json
{
  "date": "2026-02-14",
  "config": "default",
  "exercises": [
    { "file": "controlled-lines", "level": 1 },
    { "file": "stacking", "level": 4 }
  ]
}
```

This log is the foundation for future spaced repetition — it captures what was generated and when, without requiring session feedback yet.

## Justfile Integration

```just
# Generate today's exercise regiment.
regiment *args:
    bun run scripts/regiment.ts {{args}}
```

Usage:
- `just regiment` — use `configs/regiment/default.json`
- `just regiment configs/regiment/rendering-focus.json` — use a named preset
- `just regiment '{"count":5,"distribution":{"1":0.5,"3":0.5}}'` — inline JSON

## Future: Spaced Repetition

> **TODO**: The history log captures generation data. A future iteration will read this log to bias sampling toward exercises not seen recently (LRU weighting), then evolve toward interval-based scheduling (Leitner boxes or SM-2). The script architecture supports this — the sampling step just needs an additional weight modifier derived from the history.
