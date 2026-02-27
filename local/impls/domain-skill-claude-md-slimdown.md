---
type: impl
description: Implementation plan for the /domain skill, global CLAUDE.md slim-down, and context domain infrastructure.
tags:
  - inbox
  - meta
  - knowledge-management
spec: "[[multi-vault-feasibility]]"
project:
created_at: 2026-02-13
---

## Phase 0: `/domain` Skill + Global CLAUDE.md Slim-Down — Implementation Plan

### Goal

Build the `/domain` skill and refactor the global CLAUDE.md so that vault-specific conventions are loaded on demand via context domains. This is Phase 0 of the multi-vault feasibility plan — the prerequisite infrastructure that enables scaling to N vaults without global file growth.

### Context

Today, the global `~/.claude/CLAUDE.md` (~390 lines) contains the full Data Relay section (~80 lines of vault-specific rules, write destinations, tagging, quest anchoring, interaction patterns). Adding sections for each new vault would bloat this file. The solution: a `/domain <name>` skill that loads a vault's CLAUDE.md on demand, and a slimmed global file that contains only universal content plus a pointer to the domain system.

**Terminology:**
- **Context domain**: Canonical term for a vault ecosystem with its own conventions, skills, and CLAUDE.md.
- **Domain**: Short form used in skill names, commands, and config.
- **Domain vault**: A vault in the context domain system, identified by `type: domain` frontmatter in its CLAUDE.md.

Key files today:
- `~/configs/minimal/robots/CLAUDE.md` — source of truth for global CLAUDE.md (symlinked to `~/.claude/CLAUDE.md`)
- `~/vaults/the_data_relay/CLAUDE.md` — Data Relay's project-level conventions
- `~/.claude/skills/relay-*` — symlinks to `~/vaults/the_data_relay/skills/relay-*`

### Deliverables

#### 1. Domain registry

**File:** `~/configs/minimal/robots/domains.json`
**Symlinked to:** `~/.claude/domains.json`

```json
{
  "data-relay": {
    "path": "~/vaults/the_data_relay",
    "orientation_files": ["README.md", "organization.md"],
    "skill_prefix": "relay"
  }
}
```

Extensible — one entry per vault. Audit log path follows convention: `<vault_path>/logs/skill_audit.jsonl` (not configured per domain).

**Design decisions:**
- Convention over configuration for audit log path — every domain vault uses `logs/skill_audit.jsonl`. Simpler, no per-domain config needed.
- `orientation_files` lists files to read alongside CLAUDE.md when loading a domain. These provide structural context (README for what the vault is, organization for note types).
- `skill_prefix` documents which skill namespace belongs to each domain. Used for listing, not enforcement.

#### 2. `/domain` skill

**File:** `~/configs/minimal/robots/skills/domain/skill.md`
**Symlinked to:** `~/.claude/skills/domain`

Skill frontmatter:
```yaml
---
name: domain
description: Load a context domain's conventions into the session, or list available domains.
allowed-tools: Read, Glob, Grep
---
```

**Behavior:**
- **`/domain <name>`**: Read `~/.claude/domains.json`, resolve the named domain's vault path, read the vault's CLAUDE.md and each file listed in `orientation_files`, present loaded conventions as session context.
- **`/domain`** (no args): Read `~/.claude/domains.json`, list all available context domains with their paths and skill prefixes.

Skill prompt body reads `~/.claude/domains.json`, branches on whether an argument was provided. For a named domain: reads `CLAUDE.md` from the vault path, then reads each orientation file. Summarizes what was loaded. For no args: prints a table of available domains.

**Design decisions:**
- Skill uses `Read` tool only — no writes, no side effects. Pure context loading.
- The skill doesn't validate that the vault path exists; if it doesn't, the Read tool will error naturally. Fail fast.

#### 3. Dotfiles Justfile

**File:** `~/configs/minimal/Justfile`

```just
# Minimal dotfiles task runner

[private]
default:
    @just --list --unsorted

# Symlink Claude Code config (domain skill + registry) to ~/.claude/
install-claude:
    mkdir -p ~/.claude/skills
    @if [ -L ~/.claude/domains.json ]; then \
        echo "  skip: domains.json (already linked)"; \
    else \
        ln -s ~/configs/minimal/robots/domains.json ~/.claude/domains.json; \
        echo "  link: domains.json"; \
    fi
    @if [ -L ~/.claude/skills/domain ]; then \
        echo "  skip: domain skill (already linked)"; \
    else \
        ln -s ~/configs/minimal/robots/skills/domain ~/.claude/skills/domain; \
        echo "  link: domain skill"; \
    fi
```

**Design decisions:**
- Mirrors the relay Justfile's `install-skills` pattern: check for existing symlink, skip if present, create if not.
- Separate from dotbot's `install.conf.yaml` for ad-hoc re-linking without running the full install.

#### 4. Dotbot install config update

**File:** `~/configs/minimal/install.conf.yaml`

Add to the `link` section:
```yaml
~/.claude/domains.json:         robots/domains.json
~/.claude/skills/domain:        robots/skills/domain
```

**Design decisions:**
- Dotbot handles fresh installs; Justfile handles ad-hoc. Both create the same symlinks.

#### 5. Global CLAUDE.md slim-down

**File:** `~/configs/minimal/robots/CLAUDE.md`

**Remove:** The entire "The Data Relay" section (from `## The Data Relay` through the end of "Skill Audit Log") — roughly lines 303–381.

**Remove:** The sync notice paragraph from the Data Relay's CLAUDE.md (line 10 of `~/vaults/the_data_relay/CLAUDE.md`).

**Add:** New "Context Domains" section replacing the removed content:

```markdown
## Context Domains

March organizes knowledge across Obsidian vaults called context domains. Each domain has its own conventions, CLAUDE.md, and Claude Code skills.

- **`/domain <name>`**: Load a context domain's conventions into the session.
- **`/domain`** (no args): List available context domains.
- **Domain registry**: `~/.claude/domains.json`.
- **Default domain**: `data-relay`. If the current session is not inside a domain vault (detected by `type: domain` frontmatter in the project CLAUDE.md), invoke `/domain data-relay` to establish context. This applies to non-domain projects, bare directories, and any repo whose CLAUDE.md lacks `type: domain`.
- **Audit log**: After every domain skill invocation (`/relay-*` and any other domain-prefixed skills), append a log entry to `<vault_path>/logs/skill_audit.jsonl`. Convention, not configured per domain.
```

**Revise Critical Reminders:**

| Current | Revised |
|---------|---------|
| `**Skill Audit Log:** Every /relay-* skill invocation MUST be logged to ~/vaults/the_data_relay/logs/skill_audit.jsonl immediately after the skill completes. No exceptions.` | `**Skill Audit Log:** After every domain skill invocation (/relay-* and any other domain-prefixed skills), append a log entry to the active domain's logs/skill_audit.jsonl immediately after the skill completes. No exceptions.` |
| *(new)* | `**Default context domain.** If the session is not inside a domain vault (type: domain in project CLAUDE.md), invoke /domain data-relay at session start. Always. No exceptions. The Data Relay is the default context for every session.` |
| `Proactively use relay skills.` | `Proactively use domain skills. Look for opportunities to invoke /relay-* (and other domain-prefixed) skills independently — don't wait to be asked.` |
| `invoke /relay-reflect to surface learnings` | `invoke /relay-reflect (or the active domain's reflect skill) to surface learnings` |
| `propose saving it with /relay-impl` | `propose saving it with the active domain's impl skill (e.g. /relay-impl)` |

The audit log JSON schema and field guidance stays in the global file as universal infrastructure.

**Design decisions:**
- Sync notice removed because the global file and vault CLAUDE.md are now decoupled. The global file points to `/domain`; each vault's CLAUDE.md is self-contained.
- Audit log schema stays global because it's infrastructure shared across all domains, not domain-specific content.
- Default domain rule in Critical Reminders (not just Context Domains section) because it must not be missed — it governs every session start.

#### 6. Data Relay CLAUDE.md frontmatter

**File:** `~/vaults/the_data_relay/CLAUDE.md`

Add frontmatter:
```yaml
---
type: domain
---
```

Remove the sync notice (line 10):
> **Sync notice:** The Data Relay section of `~/.claude/CLAUDE.md` mirrors the content of this file so that relay conventions are available in every session, regardless of working directory. When making changes to this file, ask March if the change should also be synced to the global CLAUDE.md.

Replace with:
> When you notice a change to this file — or a new convention, rule, or pattern that would benefit from being in the global CLAUDE.md — proactively suggest the update to March. Don't wait to be asked. The global file also has a "Critical Reminders" section at the top for directives that must not be missed; suggest additions there when a rule is important enough to warrant top-level visibility.

**Design decisions:**
- `type: domain` is the detection mechanism. Claude checks for this frontmatter to know whether it's already inside a domain vault.
- The "suggest updates" note replaces the sync notice — the files are decoupled now, but the proactive suggestion behavior is still valuable.

#### 7. Feasibility doc update

**File:** `~/vaults/the_data_relay/docs/multi-vault-feasibility.md`

Update throughout:
- Replace "domain" (loose usage) with "context domain" in prose sections.
- Update the "Resolved: Global CLAUDE.md scaling via `/domain` skill" section with final implementation details: dotfiles paths, `~/.claude/domains.json` symlink, `type: domain` frontmatter detection, Justfile + dotbot for symlinks.
- Move "Skill naming and namespacing" from Open to Resolved — convention established.
- Add new Resolved entry: "Terminology — context domains in prose, domain in commands and config."
- Add new Resolved entry: "Audit log — convention-based path `<vault_path>/logs/skill_audit.jsonl`."
- Add new Resolved entry: "Symlink infrastructure — dotfiles Justfile (`install-claude`) + dotbot config."
- Update Phase 0 description to reflect completed implementation details.

### Files Changed

| File | Change |
|------|--------|
| `~/configs/minimal/robots/domains.json` | **New.** Context domain registry. |
| `~/configs/minimal/robots/skills/domain/skill.md` | **New.** `/domain` skill. |
| `~/configs/minimal/Justfile` | **New.** Dotfiles task runner with `install-claude` command. |
| `~/configs/minimal/install.conf.yaml` | Modified. Add domain symlinks to link section. |
| `~/configs/minimal/robots/CLAUDE.md` | Modified. Remove Data Relay section, add Context Domains section, generalize Critical Reminders, add default domain reminder. |
| `~/vaults/the_data_relay/CLAUDE.md` | Modified. Add `type: domain` frontmatter, remove sync notice. |
| `~/vaults/the_data_relay/docs/multi-vault-feasibility.md` | Modified. Update terminology, mark decisions resolved, reflect final implementation. |

### Architecture Notes

```mermaid
graph TB
    subgraph Dotfiles["~/configs/minimal/robots/"]
        DJ[domains.json]
        DS[skills/domain/skill.md]
        GC[CLAUDE.md<br>global, slimmed]
    end

    subgraph ClaudeConfig["~/.claude/"]
        DJL[domains.json] -.symlink.-> DJ
        DSL[skills/domain/] -.symlink.-> DS
        GCL[CLAUDE.md] -.symlink.-> GC
    end

    subgraph Vault["~/vaults/the_data_relay/"]
        VC[CLAUDE.md<br>type: domain]
        VS[skills/relay-*/]
    end

    DSL -->|reads| DJL
    DSL -->|"/domain data-relay"| VC
    GCL -->|"points to /domain"| DSL
    VS -.symlink.-> ClaudeConfig
```
