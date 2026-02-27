---
type: codex
description: Architecture pattern for scaling Claude Code conventions across multiple projects using on-demand context loading.
tags:
  - codex
  - inbox
  - knowledge-management
  - meta
sources:
  - "https://docs.anthropic.com/en/docs/claude-code/memory#claudemd"
  - "https://docs.anthropic.com/en/docs/claude-code/tutorials/custom-slash-commands"
related:
  - "[[multi-vault-feasibility]]"
  - "[[domain-skill-claude-md-slimdown]]"
created_at: 2026-02-13
---

## Claude Code Context Domains

A **context domain** is a project ecosystem with its own conventions, CLAUDE.md, and Claude Code skills. The pattern solves a scaling problem: as you add distinct projects with distinct conventions (different vaults, different codebases, different collaboration roles), a single global CLAUDE.md grows unbounded. Context domains keep the global config lean and load project-specific conventions on demand.

### The problem

Claude Code loads instructions from two places:

1. **Global CLAUDE.md** (`~/.claude/CLAUDE.md`) — always loaded.
2. **Project CLAUDE.md** (in the repo root) — loaded when working inside that directory.

If you have N projects with distinct conventions, you either duplicate conventions across project CLAUDE.md files (drift risk) or pack everything into the global file (bloat, irrelevant context). Neither scales.

### The solution: `/domain` skill + registry

```mermaid
graph LR
    G[Global CLAUDE.md<br>lean, universal] -->|points to| D[/domain skill]
    D -->|reads| R[domains.json<br>registry]
    R -->|resolves| V1[Vault A<br>CLAUDE.md]
    R -->|resolves| V2[Vault B<br>CLAUDE.md]
    R -->|resolves| V3[Vault C<br>CLAUDE.md]
```

**Three components:**

1. **Domain registry** (`~/.claude/domains.json`) — maps domain names to vault paths and metadata:

   ```json
   {
     "data-relay": {
       "path": "~/vaults/the_data_relay",
       "orientation_files": ["README.md", "organization.md"],
       "skill_prefix": "relay"
     }
   }
   ```

2. **`/domain` skill** — reads the registry, loads a vault's CLAUDE.md and orientation files into the session. `/domain <name>` loads a specific domain; `/domain` with no args lists available domains.

3. **`type: domain` frontmatter** — added to each domain vault's project CLAUDE.md. This is the detection mechanism: if Claude is in a directory whose CLAUDE.md has `type: domain`, it knows it's already inside a domain vault and doesn't need to invoke `/domain`.

### Default domain behavior

The key design choice: one domain is designated as the **default**. If a session starts outside any domain vault (no `type: domain` in the project CLAUDE.md, or no CLAUDE.md at all), the default domain is auto-loaded. This ensures conventions are always active without requiring manual invocation.

The default domain rule lives in the global CLAUDE.md's Critical Reminders — the highest-visibility location — because missing it means an entire session runs without conventions.

### Skill namespacing

Each domain vault has a skill prefix (`relay-*`, `gallery-*`, etc.). All skills coexist in `~/.claude/skills/` via symlinks. The `/domain` context tells Claude which prefix is active. The `skill_prefix` field in the registry documents the mapping.

### Convention-based audit logging

Every domain vault uses `logs/skill_audit.jsonl` by convention. The path is not configured per domain — it's a structural convention of the vault chassis. This keeps the registry simple and makes the pattern self-documenting.

### What stays global vs what moves to domains

| Global CLAUDE.md | Domain CLAUDE.md |
|-----------------|-----------------|
| Identity, persona | Vault-specific rules |
| Universal working patterns | Write destinations and templates |
| Coding principles (TigerStyle, etc.) | Tagging conventions |
| Tech stack context | Skill interaction patterns |
| Audit log schema | Artifact types and workflows |
| Default domain rule | Claude's collaboration role |

The split follows a simple heuristic: if it applies regardless of which project you're in, it's global. If it only matters inside a specific vault, it's domain-specific.

### Adding a new domain

1. Create the vault with its own CLAUDE.md (include `type: domain` frontmatter).
2. Add an entry to `domains.json`.
3. Build domain-specific skills with the chosen prefix.
4. Symlink skills to `~/.claude/skills/`.
5. The `/domain` skill can now load it on demand.
