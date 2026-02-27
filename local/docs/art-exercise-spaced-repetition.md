---
type: doc
description: Design doc for a spaced repetition system layered on top of weighted random sampling for art exercise selection, based on SM-2.
tags:
  - inbox
project: atelier
created_at: 2026-02-15
---

# Art Exercise System: Spaced Repetition

## Overview

A weighted random sampling system selects art exercises from levels 1–10 (based on 50 Drawing Exercises Companion by Tieran/Brokendraw). Spaced repetition layers on top to reinforce exercises the artist struggles with, ensuring weak areas are revisited at optimal intervals.

## Base System: Weighted Random Sampling

### Configuration

```json
{
  "count": 4,
  "max_review": 2,
  "distribution": {
    "1": 3,
    "2": 5,
    "3": 12,
    "4": 15,
    "5": 18,
    "6": 15,
    "7": 12,
    "8": 10,
    "9": 7,
    "10": 3
  }
}
```

- **Count:** 4 exercises per session (targeting 1–1.5 hour sessions, ~15–22 min per exercise)
- **Max Review:** Maximum number of slots that can be filled by due review exercises. Remaining slots are filled by random sampling. Prevents sessions from becoming entirely review-driven.
- **Distribution:** Bell curve centered on levels 4–6 for intermediate-level training. Levels 1–2 are maintenance; 8–10 are stretch goals.
- Sampled exercises are **sorted by level ascending** within a session to create a natural warm-up → core → stretch arc.
- A **limited reroll option** is available for outlier samples that feel counterproductive. Maximum 2 rerolls per day. Unlimited rerolls are not allowed — that defeats the purpose.

### Role Division

The probability distribution is the **discovery mechanism** — it ensures broad coverage across levels over time. Spaced repetition is the **reinforcement mechanism** — it ensures weak exercises are retained.

## Spaced Repetition Layer

### Algorithm

Based on SM-2 (the algorithm behind Anki), adapted for a practice context rather than flashcard recall.

### Rating Scale

After completing an exercise, rate it on a three-tier scale:

| Rating | Meaning |
|--------|---------|
| **Pass** | Felt solid, understood the concept, executed well |
| **Shaky** | Partially understood or executed, gaps remain |
| **Fail** | Could not complete meaningfully, major gaps |

### Interval Schedule

Each tracked exercise stores a current **interval** (days until next review) and an **ease factor** (multiplier controlling how fast intervals grow).

**Starting values:** interval = 1 day, ease factor = 2.0

**After each encounter:**

- **Pass** → `interval = interval × ease_factor`. Exercise is solid; push it further out. Progression example: 1 → 2 → 4 → 8 → 16 → 32 days.
- **Shaky** → `interval = interval × 1.2`, ease factor decreases by 0.15 (floor: 1.3). Comes back sooner and intervals grow more slowly going forward.
- **Fail** → `interval` resets to 1 day. Ease factor decreases by 0.2 (floor: 1.3). The exercise reappears next session.

### Graduation

Once an exercise's interval exceeds **60 days**, it is considered "graduated." It exits the review queue and can only reappear through normal random sampling. This prevents the review queue from growing unboundedly.

### Integration with Random Sampling

Each session has `count` slots (default 4). The system fills them as follows:

1. Check: are any exercises **due for review** today?
2. Due exercises fill slots first, up to `max_review` slots per session.
3. Remaining `count - filled_review_slots` slots are filled by weighted random sampling from the probability distribution.
4. If more exercises are due than `max_review` allows, prioritize: **fail > shaky > longest overdue**. Deferred exercises remain due for the next session.

The `max_review` cap is critical — a session that is entirely review kills the exploratory benefit of the distribution. Start with `max_review: 2` and adjust as the review queue grows.

### Bootstrapping (Cold Start)

There is no bootstrap problem. Exercises enter the spaced repetition system **only after they've been encountered** through random sampling (lazy initialization). On day one, the review queue is empty and all slots are random. The review pool grows organically over sessions.

**Optional pre-seeding:** If there are known weak exercises from prior practice, seed up to 5–10 of them manually: weak spots at short intervals (3–5 days), known strengths at long intervals (30+ days). Don't try to backfill entire history.

### Exercise Identification

Exercises are identified by their **filename stem** — the markdown filename without the `.md` extension. For example, `coin-flips.md` has the ID `coin-flips`. This is used consistently across daily note frontmatter, event logs, and SR state lookups. There is no separate numeric ID scheme.

### Spaced Repetition State Storage

SR state lives in each exercise file's YAML frontmatter (in `exercises/`), not in a separate state file. After an exercise is first rated, the following fields are added to its frontmatter:

```yaml
exercise_level: 3
# ... existing fields ...
last_reviewed: 2026-02-15
interval_days: 4
ease_factor: 2.0
next_due: 2026-02-19
sr_status: active
```

- `sr_status`: `"active"` (in the review queue) or `"graduated"` (interval exceeded 60 days, exited the queue).
- Exercises with no SR fields have never been encountered — they live in the pure random pool.
- Rating history and delay history are derivable from the event log (`meta/exercise-events.jsonl`) and are not duplicated in frontmatter. Exercise files carry only current SR state.

At sampling time, the script scans all `exercises/*.md` frontmatter to find exercises with `next_due <= today` and `sr_status === "active"`.

### Daily Note Format & Post-Session Workflow

Session results are recorded in the frontmatter of the daily markdown notes already generated by the script. The script provides a **post-session command** (`bun run scripts/regiment.ts rate`) that:

1. Prompts the artist to rate each exercise from the day's session (pass / shaky / fail)
2. Writes the `results` mapping into the daily note's frontmatter
3. Updates each exercise's spaced repetition state in its exercise file frontmatter

After running the post-session command, the daily note looks like:

```yaml
---
date: 2026-02-15
config: default
rerolls: 0
exercises:
  - "coin-flips"
  - "softening"
  - "combining"
  - "texture-cubes"
results:
  coin-flips: pass
  softening: shaky
  combining: pass
  texture-cubes: fail
review_backlog: 3
review_delays:
  softening: 2
---
```

### Event Log

All session and rating data is also written to `meta/exercise-events.jsonl` as a fast-read duplicate of what's in daily note frontmatter. Two event types, discriminated by a `type` field:

**Session event** (written at generation time):
```json
{"type": "session", "date": "2026-02-15", "config": "default", "exercises": ["coin-flips", "softening", "combining", "texture-cubes"]}
```

**Rating event** (written after post-session rating):
```json
{"type": "rating", "date": "2026-02-15", "results": {"coin-flips": "pass", "softening": "shaky"}, "review_backlog": 3, "review_delays": {"softening": 2}}
```

The event log is the primary source for deriving per-exercise rating history and delay history — no need to scan individual daily files.

## Metrics

The following metrics are tracked to monitor system health and practice patterns:

### Per-Exercise Metrics

- **Review delay:** Days between an exercise's `next_due` date and the date it was actually completed. A delay of 0 means it was done on the day it was due. Consistently high delays for certain exercises may indicate the review queue is backing up or `max_review` is set too low.

### Aggregate Metrics

- **Actual frequency distribution:** Track the cumulative count of exercises completed per level over a rolling window (e.g., last 30 sessions). Compare against the target distribution to detect drift. If review queue obligations are consistently pulling you toward certain levels, the actual distribution will diverge from the configured weights — a signal to rebalance.
- **Level hit rate:** Per level, the percentage of sessions that included at least one exercise from that level. Useful for catching levels that are theoretically weighted but rarely sampled in practice (especially levels 9–10 at low weights).

### Per-Session Metrics

- **Review backlog:** Number of exercises overdue at session start. Recorded in the daily note frontmatter as a snapshot. A steadily growing backlog is a signal to increase `max_review`, increase session frequency, or prune graduated exercises more aggressively.

## Tuning Over Time

- If consistently rerolling certain levels, adjust the distribution weights rather than fighting the system.
- The distribution should **drift upward** over the year as skill develops. By end of 2026, the center of gravity can shift from levels 4–6 toward 5–7.
- During focused periods (e.g., "Back to Basics" bursts), temporarily shift weight toward levels 3–5. During project-heavy periods (e.g., Baker's Dozen, Burdens), shift toward 6–8.
