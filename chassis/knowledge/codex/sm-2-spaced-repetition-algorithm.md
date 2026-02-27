---
type: codex
description: The SM-2 spaced repetition algorithm — origins, core mechanics, Anki's adaptation, and modern successors.
tags:
  - codex
  - inbox
  - code-design
sources:
  - "https://super-memory.com/english/ol/sm2.htm"
  - "https://www.supermemo.com/en/blog/optimization-of-learning"
  - "https://faqs.ankiweb.net/what-spaced-repetition-algorithm"
  - "https://github.com/open-spaced-repetition/anki-sm-2"
  - "https://github.com/open-spaced-repetition/fsrs4anki/wiki/The-Algorithm"
  - "https://supermemo.guru/wiki/SuperMemo_Algorithm"
  - "https://ncase.me/remember/"
  - "https://github.com/open-spaced-repetition/fsrs4anki/wiki/spaced-repetition-algorithm:-a-three%E2%80%90day-journey-from-novice-to-expert"
related:
  - "[[codex/bun-readline-piped-stdin-bug|Bun readline piped stdin bug]]"
created_at: 2026-02-16
---

# SM-2 Spaced Repetition Algorithm

SM-2 is the scheduling algorithm behind nearly every modern spaced repetition system. Created by Piotr Wozniak in 1987 and described in his 1990 Master's thesis *Optimization of Learning*, it remains the default in tools like [[Anki]] and [[Mnemosyne]] three decades later.

## Origins

Wozniak built SuperMemo 1.0 for DOS in December 1987 (Turbo Pascal 3.0, IBM PC). The goal: apply optimization procedures to individual learning items, differentiating by difficulty. The algorithm used in SuperMemo versions 1.0–3.0 became known as SM-2 after the most popular version (SuperMemo 2). There was never an SM-1.

In his first year using it (English vocabulary), Wozniak memorized 10,255 items at 41 minutes/day with 89.3% retention — an acquisition rate of 270 items/year/min.

## Core Mechanics

SM-2 tracks two values per item:

- **Ease factor (EF):** How easy the item is to remember. Range: 1.3–2.5. Initial value: 2.5.
- **Interval:** Days until next review.

### Rating Scale

The original uses a 0–5 quality scale:

| Rating | Meaning |
|--------|---------|
| 5 | Perfect response |
| 4 | Correct after hesitation |
| 3 | Correct with serious difficulty |
| 2 | Incorrect, but correct answer seemed easy to recall |
| 1 | Incorrect, correct answer remembered |
| 0 | Complete blackout |

### Interval Calculation

If quality >= 3 (correct response):
- 1st successful review: interval = 1 day.
- 2nd successful review: interval = 6 days.
- Subsequent: interval = previous interval x EF.

If quality < 3 (failure): reset interval to 1 day, restart the repetition count. EF is unchanged on failure in the original algorithm.

### Ease Factor Update

After each review:

```
EF' = EF + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
```

This formula decreases EF for lower quality ratings and increases it for higher ones. EF never drops below 1.3.

## Anki's SM-2 Adaptation

[[Anki]] modifies SM-2 in several ways:

- **4 buttons instead of 6:** Again (fail), Hard, Good, Easy. The rationale: failures are a small fraction of total reviews, so three failure grades are unnecessary.
- **Again (fail):** Card enters relearning. Ease decreased by 20 percentage points. Interval multiplied by a configurable "new interval" factor.
- **Hard:** Ease decreased by 15 percentage points. Interval multiplied by 1.2.
- **Good:** Interval multiplied by current ease. Ease unchanged.
- **Easy:** Interval multiplied by ease x easy bonus. Ease increased by 15 percentage points.
- **Learning phase isolation:** Failures during initial learning do not decrease ease. This prevents "ease hell" — a common SM-2 complaint where early failures permanently suppress an item's intervals.
- **Interval fuzz:** Small random noise added to intervals to prevent cards introduced on the same day from clustering together.
- **Configurable initial steps:** SM-2 hardcodes 1 day then 6 days. Anki allows arbitrary learning step sequences.

### Ease Floor

Both SM-2 and Anki enforce a minimum ease factor of 1.3 (130%). This prevents items from collapsing into perpetual daily review.

## Our Atelier Adaptation

The exercise regiment script adapts SM-2 with a simplified three-tier rating:

| Rating | Interval | Ease adjustment |
|--------|----------|-----------------|
| pass | interval x ease | unchanged |
| shaky | interval x 1.2 | ease - 0.15 |
| fail | reset to 1 day | ease - 0.20 |

Initial ease: 2.0 (lower than Anki's 2.5, since art exercises have higher inherent difficulty than flashcard recall). Ease floor: 1.3. Graduation threshold: 60+ day interval — at that point, the exercise is considered mastered and exits the review queue.

SR state lives in exercise file [[YAML]] frontmatter rather than a separate state file, making each exercise self-contained.

See the design doc at `docs/art-exercise-spaced-repetition.md` for full implementation details.

## Modern Successor: FSRS

FSRS (Free Spaced Repetition Scheduler), developed by Jarrett Ye, is the primary modern alternative to SM-2. Integrated into Anki as an optional feature since version 23.10.

Key differences from SM-2:

- **Three-variable model:** Difficulty, Stability, and Retrievability (DSR) replace the single ease factor.
- **Machine learning optimizer:** Uses review history to learn per-user memory patterns, rather than relying on fixed formulas.
- **21 parameters** (vs. SM-2's 2 per item), calibrated from ~700 million reviews across 20,000 users.
- **Better delay handling:** Adapts gracefully when users take breaks, rather than blindly applying the next scheduled interval.
- **~20–30% fewer reviews** for the same retention rate, according to benchmarks.

FSRS is worth considering if the atelier exercise system outgrows SM-2's fixed formulas — particularly if per-exercise difficulty varies widely enough that a learning optimizer would provide meaningful gains.

## Further Reading

- [Wozniak's SM-2 algorithm description](https://super-memory.com/english/ol/sm2.htm) — The original 1990 algorithm specification.
- [Full thesis: Optimization of Learning](https://www.supermemo.com/en/blog/optimization-of-learning) — The complete Master's thesis containing SM-2.
- [SuperMemo Algorithm family](https://supermemo.guru/wiki/SuperMemo_Algorithm) — Evolution from SM-0 through SM-18+.
- [Anki FAQ: What algorithm does Anki use?](https://faqs.ankiweb.net/what-spaced-repetition-algorithm) — Official explanation of Anki's SM-2 variant vs. FSRS.
- [Anki SM-2 Python implementation](https://github.com/open-spaced-repetition/anki-sm-2) — Clean reference implementation of Anki's SM-2 adaptation.
- [FSRS algorithm specification](https://github.com/open-spaced-repetition/fsrs4anki/wiki/The-Algorithm) — The math behind FSRS.
- [Spaced Repetition Algorithm: Novice to Expert](https://github.com/open-spaced-repetition/fsrs4anki/wiki/spaced-repetition-algorithm:-a-three%E2%80%90day-journey-from-novice-to-expert) — Three-day deep dive from SM-2 basics to FSRS internals.
- [How To Remember Anything Forever-ish](https://ncase.me/remember/) — Nicky Case's interactive explainer on spaced repetition principles.
