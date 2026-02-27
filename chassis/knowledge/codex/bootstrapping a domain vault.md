---
type: codex
description: Step-by-step procedure for standing up a new domain vault from the vault chassis — required files, directories, templates, and configuration.
tags:
  - codex
  - inbox
  - knowledge-management
  - meta
sources:
  - "[[multi-vault-feasibility]]"
related:
  - "[[claude code context domains]]"
  - "[[claude code sessionstart hooks]]"
created_at: 2026-02-14
---

# Bootstrapping a Domain Vault

How to stand up a new domain vault that supports all 12 chassis skills (`domain-*`). Derived from the first bootstrap: the Atelier (art studies vault), February 2026.

## Prerequisites

- Domain registry exists at `~/.claude/domains.json`
- Chassis skills are symlinked to `~/.claude/skills/domain-*/`
- SessionStart hook (`load-domain.sh`) is configured

## Required Flat Files (5)

Create at the vault root with correct frontmatter. Seed empty — March populates.

| File | Key Frontmatter | Notes |
|------|----------------|-------|
| `TODO.md` | `type: todo` | |
| `garden.md` | `type: garden` | Needs section headers: ideas & thoughts, sprouts, threads, offshoots, compost |
| `commentary.md` | `type: commentary` | Needs section headers: Observations, Opinions, Ideas |
| `tags.md` | `type: registry` | Subject tags table (domain-specific) + status tags table (standard across all domains) |
| `tools.md` | `type: tool` | Optional |

## Required Directories

| Directory | Purpose | Notes |
|-----------|---------|-------|
| `chassis/tracking/missions/` | Mission notes | Individual notes per mission |
| `chassis/tracking/operations/` | Operation notes | Individual notes per operation |
| `chassis/tracking/projects/` | Project notes | Individual notes per project |
| `chassis/tracking/quests/` | Quest notes | Skills write here via `/domain-quest` |
| `chassis/knowledge/codex/` | Knowledge notes | Skills write here via `/domain-codex` |
| `chassis/knowledge/inbox/` | Draft notes | Skills write here via `/domain-note` |
| `chassis/knowledge/notes/` | Reviewed notes | March promotes from inbox |
| `chassis/knowledge/evergreens/` | Promoted notes | March promotes from notes/codex |
| `chassis/knowledge/maps/` | Topic entry points | Optional |
| `local/` | Domain-specific content | Subdirectories vary per domain |
| `meta/templates/` | Note templates | Domain-agnostic + domain-specific |
| `meta/scripts/` | Utility scripts | Optional |
| `meta/outputs/` | Generated content | Landing zone for scripted outputs |
| `bases/` | Obsidian Base views | Queryable indexes for tracking types |
| `logs/` | Audit trail | Must contain `skill_audit.jsonl` (can be empty) |
| `skills/` | Domain-specific skills | Optional |
| `periodics/` | Recurring content | Optional |

## Required Templates

Copy from the Data Relay (`~/vaults/the_data_relay/meta/templates/`). These are domain-agnostic:

| Template | Used by |
|----------|---------|
| `draft.md` | `/domain-note` |
| `codex.md` | `/domain-codex` |
| `evergreen.md` | March (manual promotion) |

Templates for domain-specific artifact types (e.g., `exercise.md` in the Atelier) are added alongside these.

**Not required for all domains:** `doc.md`, `impl.md`, `snippet.md`, `dashboard.md`, `map.md` — add only if the domain uses those artifact types.

## Required Documentation (3 files)

| File | Purpose | Key requirement |
|------|---------|----------------|
| `CLAUDE.md` | Vault conventions for Claude | Must have `type: domain` in frontmatter. Adapt from Data Relay: what this is, rules, Claude's role, write destinations, tagging, interaction patterns, audit log. |
| `organization.md` | Note type definitions | Adapt from Data Relay: type hierarchy, flat file types, directory types, zet workflow. Add domain-specific types. |
| `README.md` | Orientation document | Vault purpose, structure, linking conventions, skills section. Loaded by SessionStart hook. |

## Configuration

### Register in `domains.json`

```json
"<domain-name>": {
    "path": "~/vaults/<vault>",
    "orientation_files": ["README.md", "organization.md"],
    "skill_prefix": "<prefix>"
}
```

The `skill_prefix` is the namespace for future domain-specific skills (e.g., `relay`, `atelier`).

### Audit log

Create `logs/skill_audit.jsonl` (empty file). Convention-based path — no per-domain configuration needed.

## What to Defer

Not everything needs to exist at bootstrap:

- **Domain-specific skills** — chassis skills work immediately. Add `<prefix>-*` skills as workflows demand.
- **Hierarchy content** — flat files can be empty. March populates missions/operations/projects as priorities emerge.
- **Knowledge seeding** — inbox and codex can start empty. Content accumulates through use.
- **Additional templates** — `doc.md`, `map.md`, etc. can be added later if the domain needs them.

## Verification

After bootstrap, test these chassis skills against the new domain:

1. `/domain-tracker <domain> <path>` — reads empty tracking files without errors
2. `/domain-lookup <domain> <path> <term>` — searches across directories
3. `/domain-comment <domain> <path> <text>` — appends to commentary
4. `/domain-review <domain> <path>` — finds inbox-tagged notes (or reports none)

## Lessons from the First Bootstrap

- **The 70/30 split held.** ~70% of vault infrastructure (chassis) transferred with zero modification. ~30% was genuinely domain-specific (subject tags, Claude's role, domain-unique artifact types).
- **Domain-specific systems coexist cleanly.** The Atelier's exercise system (50 exercises, regiment script, daily sessions) sits alongside chassis types without interference — separate directories, separate templates, separate lifecycles.
- **Defer what you can.** Domain-specific skills, hierarchy content, and knowledge seeding are all safe to defer. The vault is functional the moment the chassis files exist.
