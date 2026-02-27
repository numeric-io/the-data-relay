---
type: doc
description: Design for migrating flat tracking files to directory-based notes and rationalizing the vault directory structure across all context domains.
tags:
  - inbox
project: "[[Project Relay - Data Relay infrastructure and workflows|Project Relay]]"
created_at: 2026-02-21
---

# Vault Directory Restructuring and Flat File Migration

## Problem

The Data Relay and Atelier vaults have grown organically to 28 and 31 top-level items respectively. Four tracking types (missions, operations, projects, quests) are packed into single flat files with H2 sections, which limits Obsidian's ability to query, link, and display them as first-class notes. The flat file format also prevents proper frontmatter-based filtering via Obsidian Bases.

The atelier already migrated operations to a directory — this design extends that pattern to all tracking types across both vaults, while rationalizing the overall directory structure into a clear chassis/local split.

**Quest:** [[Quest - Migrate flat tracking files to directory-based notes|Quest: Migrate flat tracking files]]

## Directory Structure

Consolidate top-level directories into 6 buckets. Obsidian's shortest-path link resolution means deeper nesting doesn't affect link ergonomics — `[[Project Marchhouse]]` resolves regardless of directory depth.

```
chassis/                    # Common to all context domain vaults
  tracking/                 # Work hierarchy
    missions/
    operations/
    projects/
    quests/
  knowledge/                # Knowledge pipeline + zet workflow
    codex/
    inbox/
    notes/
    evergreens/
    maps/

local/                      # Domain-specific content (varies per vault)
  # relay:   docs/, impls/, snippets/, resources/, insights/
  # atelier: exercises/, library/, courses/, plans/, assets/

periodics/                  # Recurring/time-based content (chassis — all domains)
  # atelier: dailies/
  # relay:   (TBD — available for future use)

meta/                       # Vault infrastructure
  templates/
  bases/
  configs/
  scripts/
  outputs/                  # Landing zone for scripted/generated outputs (replaces dashboards/)

skills/                     # Domain-specific skills
logs/                       # Audit logs

# Root files (stay at root)
CLAUDE.md                   # Required by Claude Code at cwd root
Justfile
README.md
organization.md
TODO.md, garden.md, commentary.md, tools.md, tags.md
```

**Data Relay:** 6 dirs + 9 root files = 15 top-level items (down from 28)
**Atelier:** 6 dirs + 9 root files = 15 top-level items (down from 31)

### Naming rationale

`chassis/` + `local/` mirrors the existing chassis/domain-specific skill terminology. `domain/` was considered but is overloaded with the "context domain" concept. `periodics/` is a top-level chassis directory because recurring/time-based content is useful across all domains.

### Items removed or relocated

- `dashboards/` — replaced by `meta/outputs/` (scripted output landing zone). The gjust `relay-status` script updates to write here.
- `insights/` — moves to `local/insights/` (relay-specific, populated by `import-insights` just task).

## Note Format for Tracking Types

Status lives in frontmatter (not inline tags), making it queryable by Obsidian Bases. Follows the atelier's existing operation template as precedent.

### Filename convention

Keep type prefix — self-describing in wikilinks, matches atelier operation precedent:

- `Mission - Become a proficient systems programmer.md`
- `Operation Ironclad - learn Rust.md`
- `Project Marchhouse - toy ClickHouse implementation.md`
- `Quest - Migrate flat tracking files to directory-based notes.md`

### Templates

**Mission:**
```yaml
---
type: mission
description:
status: todo
tags:
  - mission
created_at: {{date:YYYY-MM-DD}}
---

## Operations

## Projects
```

**Operation:**
```yaml
---
type: operation
description:
status: todo
missions:
tags:
  - operation
created_at: {{date:YYYY-MM-DD}}
---

## Goals

## Notes
```

**Project:**
```yaml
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
```

**Quest:**
```yaml
---
type: quest
description:
status: todo
project:
operation:
tags:
  - quest
created_at: {{date:YYYY-MM-DD}}
---
```

### Wikilink migration

Heading-anchored links to flat file sections become direct note links:

| Before | After |
|--------|-------|
| `[[missions#Become a proficient...\|Systems programming]]` | `[[Mission - Become a proficient systems programmer\|Systems programming]]` |
| `[[projects#Project Marchhouse...\|Project Marchhouse]]` | `[[Project Marchhouse - toy ClickHouse implementation\|Project Marchhouse]]` |
| `[[quests#Quest: Name\|Quest: Name]]` | `[[Quest - Name\|Quest: Name]]` |
| `[[operations#Operation Steward...\|Operation Steward]]` | `[[Operation Steward - overall platform investments\|Operation Steward]]` |

## Obsidian Base Views

`.base` files in `meta/bases/` replace flat files as the scannable index for each tracking type. Each base filters by `type` property and displays status, description, and parent links.

## Skill Updates

### Chassis skills (prompt-based — changes to SKILL.md instruction text)

| Skill | Change |
|-------|--------|
| `domain-context` | Read `chassis/tracking/{missions,operations,projects}/` directories. Parse frontmatter. |
| `domain-tracker` | Iterate all 4 tracking directories. Read frontmatter `status:` field. |
| `domain-quest` | Read/write individual files in `chassis/tracking/quests/`. Match by filename. Create from template. |
| `domain-focus` | Iterate `chassis/tracking/quests/`. Filter by `status != done`. |
| `domain-comment` | Quest wikilink format change only. |
| `domain-codex` | Path: `chassis/knowledge/codex/` |
| `domain-note` | Path: `chassis/knowledge/inbox/` |
| `domain-review` | Paths: `chassis/knowledge/{inbox,codex,evergreens,maps}/` |
| `domain-lookup` | Search paths updated |
| `domain-todo` | No change (TODO.md stays at root) |

### Relay-specific skills

| Skill | Change |
|-------|--------|
| `relay-doc` | Path: `local/docs/` |
| `relay-impl` | Path: `local/impls/` |
| `relay-snippet` | Path: `local/snippets/` |

### Dotfiles (`~/configs/minimal/`)

| File | Change |
|------|--------|
| `scripts/relay/status.py` | `FILES` dict → read from `chassis/tracking/` directories. `GRAPH_FILE` → `meta/outputs/`. |
| gjust `import-insights` | Output path → `local/insights/` |

## Cross-Reference Blast Radius

~20 Data Relay files contain heading-anchored wikilinks to flat files. All need updating:

- **Codex:** `beam nifs with rust and gleam.md`, `rust ownership mental model.md`
- **Docs:** `context-domain-template-design.md`, `fdp-lakehouse-subsystem-taxonomy.md`, `fdp-smoke-test-framework.md`, `smoke-test-parallelization-and-logging.md`
- **Impls:** `parallelize-smoke-test-scenarios.md`, `data-lineage-subsystem.md`
- **Evergreens:** `the boundary rule.md`
- **Inbox:** `large-document-migration-pattern.md`, `lakehouse test fixture patterns.md`
- **Snippets:** `rust-typestate-pattern.rs`
- **Commentary:** `commentary.md` (scattered references throughout)
- **Skills:** `relay-impl/SKILL.md`
- **Config:** `CLAUDE.md`, `README.md`

## Execution Order

```mermaid
flowchart TD
    A[0. Save design doc] --> B[1. Create directory structure]
    B --> C[2. Create templates]
    C --> D[3. Migrate tracking files]
    D --> E[4. Move content directories]
    E --> F[5. Update cross-references]
    F --> G[6. Create Base views]
    G --> H[7. Remove deprecated dirs]
    H --> I[8. Update chassis skills]
    I --> J[9. Update relay skills]
    J --> K[10. Update dotfiles]
    K --> L[11. Update Data Relay docs]
    L --> M[12. Migrate Atelier]
    M --> N[13. Update Atelier docs]
    N --> O[14. Update global CLAUDE.md]
    O --> P[15. Verify in Obsidian]
```
