---
type: doc
description: Design for append-only JSONL logging of all relay skill invocations.
tags:
  - inbox
  - meta
project: the_data_relay
created_at: 2026-02-09
---

# Skill Audit Log

## Problem

We have 13 relay skills but no visibility into how they're used — which skills fire most, what triggers them, whether propose-then-act skills get rejected often, or what topics correlate with which skills. Without data, tuning the system is guesswork.

## Design

An append-only JSONL log at `logs/skill_audit.jsonl`. Claude appends one line after every skill invocation. The log is tracked in git so usage history persists across sessions.

### Schema

```json
{
  "timestamp": "2026-02-09T14:30:00Z",
  "skill": "relay-snippet",
  "arguments": "Gleam opaque types for parse-don't-validate pattern",
  "reason": "Pattern worth preserving — demonstrates Boundary Rule in Gleam's type system",
  "context": {
    "working_directory": "the_data_relay",
    "topic": "iterating on snippet skill format"
  },
  "outcome": "saved"
}
```

### Fields

| Field | Description |
|---|---|
| `timestamp` | ISO-8601, UTC. |
| `skill` | Skill name from frontmatter (e.g., `relay-snippet`). |
| `arguments` | What was passed — topic, search query, or content summary. |
| `reason` | Why the skill was invoked at this moment. |
| `context.working_directory` | Project/repo directory name at time of invocation. |
| `context.topic` | Brief phrase describing the conversation topic. |
| `outcome` | `"saved"`, `"completed"`, `"proposed"`, or `"rejected"`. |

### Outcome values

- **saved** — Wrote to the vault (note, snippet, doc, commentary, etc.).
- **completed** — Read-only operation finished (tracker, lookup, context, doc-list, doc-search).
- **proposed** — Propose-then-act skill, awaiting March's response.
- **rejected** — March declined a proposal.

## Implementation

### Approach: single instruction in `CLAUDE.md`

The audit log instruction lives in the vault's `CLAUDE.md` as a dedicated section. This is always in context regardless of which skill runs — one source of truth, zero duplication across 13 skill files.

### Changes made

1. **`CLAUDE.md`** — Added "Skill Audit Log" section after "Interaction Patterns" with the schema, field guidance, and outcome values.
2. **`logs/skill_audit.jsonl`** — Created empty file. Tracked in git (not gitignored).

### Why not per-skill logging?

Duplicating the schema and instructions across 13 SKILL.md files would mean updating 13 files for any schema change. `CLAUDE.md` is the natural home — it governs all vault behavior and is always loaded.

## Future considerations

- A script to analyze the log (skill frequency, outcome distributions, topic clustering) could live in `scripts/`.
- If the log grows large, a rotation or archival convention may be needed — but at one line per skill invocation, this is unlikely to matter soon.
