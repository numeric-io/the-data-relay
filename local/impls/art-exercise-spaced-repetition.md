---
type: impl
description: Implementation plan for spaced repetition, rerolls, and event logging in the atelier regiment script.
tags:
  - inbox
  - typescript
spec: "[[docs/art-exercise-spaced-repetition|Art Exercise System: Spaced Repetition]]"
project: atelier
created_at: 2026-02-15
---

## Art Exercise Spaced Repetition — Implementation Plan

### Goal

Extend the atelier's `regiment.ts` script with three capabilities: session rerolls (up to 2 per day), a typed event log replacing the raw history file, and SM-2 spaced repetition that layers review exercises on top of weighted random sampling. The result is a self-reinforcing practice system where weak exercises resurface at optimal intervals.

### Context

**What exists today:**

- `scripts/regiment.ts` — Bun/TypeScript script that samples exercises via weighted random from `exercises/*.md` files, renders a daily session note to `periodics/dailies/`, and appends to `meta/exercise-history.jsonl`.
- `exercises/*.md` — 50 exercise files with `exercise_level: 1–10` frontmatter.
- `templates/daily-session.md` — Template with `{{date}}`, `{{config_name}}`, `{{exercise_list_yaml}}`, `{{exercise_table}}` placeholders.
- `configs/regiment/default.json` — Config with `count` and `distribution` fields.
- `meta/exercise-history.jsonl` — Append-only log of generated sessions (test data, to be wiped).

**What's changing:**

- Exercise frontmatter gains SR state fields (`last_reviewed`, `interval_days`, `ease_factor`, `next_due`, `sr_status`).
- History file becomes a typed event log (`meta/exercise-events.jsonl`).
- Daily note frontmatter switches from wikilinks to plain exercise stems for data cleanliness.
- Config gains `max_review` field.
- New `rate` subcommand for post-session exercise rating.
- YAML parsing dependency added via `scripts/package.json`.

### Deliverables

#### 1. Package setup

**File:** `scripts/package.json`

New package file scoped to the scripts directory. Single dependency:

```json
{
  "name": "atelier-scripts",
  "private": true,
  "dependencies": {
    "yaml": "^2"
  }
}
```

Install with `cd scripts && bun install`.

#### 2. Frontmatter parsing utilities

**File:** `scripts/regiment.ts` (new section)

Add YAML-based frontmatter parsing and serialization using the `yaml` package:

```typescript
import { parse as parseYaml, stringify as stringifyYaml } from "yaml";

type Frontmatter = Record<string, unknown>;

function parseFrontmatter(content: string): { frontmatter: Frontmatter; body: string }
function serializeFrontmatter(frontmatter: Frontmatter, body: string): string
```

- `parseFrontmatter` splits on `---` delimiters, parses the YAML block, returns structured frontmatter + remaining body.
- `serializeFrontmatter` re-renders `---` delimited frontmatter + body. Used when updating daily notes and exercise files in-place.

#### 3. Reroll support

**File:** `templates/daily-session.md`

Add `rerolls: 0` to template frontmatter.

**File:** `scripts/regiment.ts` — modified `main()` flow:

```typescript
async function main(): Promise<void> {
  const config = await loadConfig(Bun.argv[2]);
  const pool = await discoverExercises();
  validateConfig(config, pool);

  const today = formatDate(new Date());
  const daily_path = `${DAILIES_DIR}/${today}.md`;
  const existing = await tryReadDailyFile(daily_path);

  if (existing !== null) {
    const rerolls = existing.frontmatter.rerolls as number;
    assert(typeof rerolls === "number", "rerolls field missing or invalid");
    if (rerolls >= 2) {
      console.error("max rerolls (2) reached for today");
      process.exit(1);
    }
    const confirmed = await promptConfirm(
      `Today's session exists (${rerolls}/2 rerolls used). Regenerate? (y/n) `
    );
    if (!confirmed) process.exit(0);
    // Continue to generate — will overwrite with rerolls incremented
  }

  const reroll_count = existing !== null
    ? (existing.frontmatter.rerolls as number) + 1
    : 0;

  const selected = sampleExercises(config, pool);
  // ... render, write (overwrite allowed), append event log
}
```

```typescript
async function tryReadDailyFile(path: string): Promise<{ frontmatter: Frontmatter; body: string } | null>
async function promptConfirm(message: string): Promise<boolean>
```

`promptConfirm` reads a single line from stdin. The `writeDailyFile` function is modified to accept an `overwrite` flag (true during rerolls).

#### 4. Event log

**File:** `meta/exercise-events.jsonl` (renamed from `exercise-history.jsonl`)

Two event types, discriminated by `type` field:

```typescript
type SessionEvent = {
  type: "session";
  date: string;
  config: string;
  exercises: string[];  // stems, e.g. ["coin-flips", "softening"]
};

type RatingEvent = {
  type: "rating";
  date: string;
  results: Record<string, "pass" | "shaky" | "fail">;
  review_backlog: number;
  review_delays: Record<string, number>;
};
```

**File:** `scripts/regiment.ts` — replace `appendHistory()`:

```typescript
async function appendEvent(event: SessionEvent | RatingEvent): Promise<void>
```

Writes to `EVENTS_PATH` (`meta/exercise-events.jsonl`). The old `exercise-history.jsonl` is wiped (or deleted).

#### 5. Stem-based exercise list in frontmatter

**File:** `scripts/regiment.ts` — modify `buildExerciseListYaml()`:

```typescript
// Before: '  - "[[coin-flips|Coin Flips]]"'
// After:  '  - "coin-flips"'
function buildExerciseListYaml(exercises: Exercise[]): string {
  return exercises
    .map((exercise) => {
      const stem = exercise.filename.replace(/\.md$/, "");
      return `  - "${stem}"`;
    })
    .join("\n");
}
```

The exercise table in the note body (`buildExerciseTable`) keeps wikilinks for Obsidian rendering — only the frontmatter data changes.

#### 6. Spaced repetition state in exercise frontmatter

**File:** `exercises/*.md` — SR fields added to frontmatter after first encounter:

```yaml
exercise_level: 3
# ... existing fields ...
last_reviewed: 2026-02-15
interval_days: 4
ease_factor: 2.0
next_due: 2026-02-19
sr_status: active
```

- `sr_status`: `"active"` or `"graduated"` (interval > 60 days).
- Exercises with no SR fields are in the "never encountered" pool — pure random candidates.

**File:** `scripts/regiment.ts` — extend `Exercise` type and `discoverExercises()`:

```typescript
type Exercise = {
  filename: string;
  title: string;
  level: number;
  sr_state: SRState | null;  // null = never encountered
};

type SRState = {
  last_reviewed: string;
  interval_days: number;
  ease_factor: number;
  next_due: string;
  sr_status: "active" | "graduated";
};
```

`discoverExercises()` parses full frontmatter (via `parseFrontmatter`) instead of regex-matching `exercise_level`.

#### 7. Modified sampling with review queue

**File:** `scripts/regiment.ts` — rewrite `sampleExercises()`:

```typescript
function sampleExercises(config: Config, pool: ExercisePool, today: string): SelectedExercises

type SelectedExercises = {
  exercises: Exercise[];
  review_sources: Set<string>;  // stems that came from review queue
  review_backlog: number;       // total due exercises at session start
};
```

Flow:
1. Collect all exercises where `sr_state.next_due <= today` and `sr_status === "active"`.
2. Sort by priority: exercises whose last rating was "fail" first, then "shaky", then by days overdue (descending).
3. Take up to `config.max_review` from this queue.
4. Fill remaining `config.count - review_filled` slots with weighted random sampling (excluding review-selected exercises).
5. Return the combined list with metadata about which came from review.

Priority sorting requires reading the last rating from the events file:

```typescript
async function loadLastRatings(): Promise<Map<string, "pass" | "shaky" | "fail">>
```

Reads `exercise-events.jsonl`, processes rating events, returns the most recent rating per exercise.

#### 8. Config extension

**File:** `configs/regiment/default.json`

```json
{
  "count": 5,
  "max_review": 2,
  "distribution": { ... }
}
```

**File:** `scripts/regiment.ts` — extend `Config` type and `loadConfig()` validation:

```typescript
type Config = {
  count: number;
  max_review: number;
  distribution: Record<string, number>;
};
```

Assert `max_review >= 0` and `max_review <= count`.

#### 9. Post-session rating command

**File:** `scripts/regiment.ts` — new subcommand:

```typescript
// Entry: bun run scripts/regiment.ts rate
async function rateSession(): Promise<void>
```

Flow:
1. Read today's daily note from `periodics/dailies/{today}.md`.
2. Parse frontmatter to get exercise stems.
3. For each exercise, prompt: `"{title}" (pass / shaky / fail): `
4. Compute SR updates per the SM-2 rules:
   - **Pass:** `interval = interval × ease_factor` (or 1 day if first encounter).
   - **Shaky:** `interval = interval × 1.2`, ease factor -= 0.15 (floor 1.3).
   - **Fail:** `interval = 1`, ease factor -= 0.2 (floor 1.3).
   - **Graduation:** if `interval > 60`, set `sr_status = "graduated"`.
5. Write updated SR state to each exercise file's frontmatter.
6. Write `results`, `review_backlog`, `review_delays` to daily note frontmatter.
7. Append a `RatingEvent` to `exercise-events.jsonl`.

```typescript
function computeSRUpdate(current: SRState | null, rating: Rating, delay_days: number): SRState

type Rating = "pass" | "shaky" | "fail";
```

For first encounters (`current === null`), initialize with `interval_days: 1`, `ease_factor: 2.0`.

**Dispatch in `main()`:**

```typescript
const subcommand = Bun.argv[2];
if (subcommand === "rate") {
  await rateSession();
} else {
  // existing flow — treat argv[2] as config path
  await generateSession();
}
```

This shifts the existing `main()` logic into a `generateSession()` function.

### Files Changed

| File | Change |
|------|--------|
| `scripts/package.json` | **New.** Package manifest with `yaml` dependency. |
| `scripts/regiment.ts` | Modified. Reroll logic, event log, SR sampling, `rate` subcommand, frontmatter parsing, stem-based exercise lists. |
| `templates/daily-session.md` | Modified. Add `rerolls: 0` to frontmatter. |
| `configs/regiment/default.json` | Modified. Add `max_review: 2`. |
| `exercises/*.md` | Modified (at runtime). SR fields added to frontmatter after rating. |
| `meta/exercise-events.jsonl` | **New.** Typed event log replacing `exercise-history.jsonl`. |
| `meta/exercise-history.jsonl` | Deleted. Replaced by `exercise-events.jsonl`. |

### Architecture Notes

```mermaid
flowchart TD
    subgraph Generate["bun run regiment.ts [config]"]
        A[Load config] --> B[Discover exercises<br>+ parse SR state]
        B --> C{Due reviews?}
        C -->|Yes| D[Fill up to max_review<br>slots from review queue]
        C -->|No| E[All slots random]
        D --> F[Fill remaining<br>slots randomly]
        F --> G[Render daily note]
        E --> G
        G --> H{Today's file<br>exists?}
        H -->|No| I[Write new file]
        H -->|Yes| J{Rerolls < 2?}
        J -->|Yes| K[Prompt, overwrite,<br>increment rerolls]
        J -->|No| L[Exit: max rerolls]
        I --> M[Append session event]
        K --> M
    end

    subgraph Rate["bun run regiment.ts rate"]
        R1[Read today's daily note] --> R2[Prompt ratings<br>per exercise]
        R2 --> R3[Compute SR updates]
        R3 --> R4[Write SR state to<br>exercise frontmatter]
        R4 --> R5[Write results to<br>daily note frontmatter]
        R5 --> R6[Append rating event]
    end
```
