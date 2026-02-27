---
type: doc
description: Initial design sketch for a template repo that scaffolds new context domain vaults.
tags:
  - inbox
project: "[[Project Relay - Data Relay infrastructure and workflows|Project Relay]]"
created_at: 2026-02-17
---

# Context Domain Template Repo — Initial Design

Early design sketch. Captures the idea and directional decisions while fresh; not a full spec.

## Problem

Standing up a new context domain vault is manual — copy files from an existing vault, adjust CLAUDE.md by hand, create directories, register in `domains.json`. The atelier was done this way. A template repo codifies the pattern so future domains don't require that same work.

## Core Idea

A Git repo that serves as both a copyable scaffold and an interactive onboarding experience. Clone the repo, run the onboarding, answer questions about what the domain is for, and get a working vault with tailored CLAUDE.md directives, templates, and directory structure.

## Two Layers

**Chassis (deterministic, always present):**
- Root flat files: `TODO.md`, `garden.md`, `commentary.md`, `tags.md`, `tools.md`
- Tracking directories: `chassis/tracking/{missions,operations,projects,quests}/` — individual notes per entry with frontmatter metadata
- Knowledge directories: `chassis/knowledge/{codex,inbox,notes,evergreens,maps}/`
- Meta files: `CLAUDE.md` (with `type: domain` frontmatter), `README.md`, `organization.md`
- Infrastructure directories: `meta/templates/`, `meta/scripts/`, `meta/outputs/`, `bases/`, `logs/`, `skills/`, `periodics/`
- Templates: `draft.md`, `codex.md`, `evergreen.md`, `mission.md`, `operation.md`, `project.md`, `quest.md`
- Infrastructure: `Justfile`, `.gitignore`, `.claude/settings.local.json`, `logs/skill_audit.jsonl`

**Prompted (generated from onboarding answers):**
- Custom directories and their CLAUDE.md write-destination rules
- Custom note types and their templates
- Domain-specific skill stubs (`skills/<name>/SKILL.md`)
- Tailored `README.md` and `organization.md` reflecting the domain's purpose and taxonomy
- `.claude/settings.local.json` permission grants based on domain needs
- Domain-specific Justfile recipes

## Onboarding

The onboarding should be a Claude Code skill (`/domain-init`) rather than a standalone script — the value is in the interactive conversation where Claude generates suggestions from user descriptions.

Flow:
1. Domain name, purpose, description
2. Custom directories and flat files — user describes intent (e.g., "`pictures/`, where I store photos from practice"), Claude generates CLAUDE.md directive language
3. Custom note types and templates
4. Domain-specific skills — scaffold `SKILL.md` stubs
5. External access needs → `.claude/settings.local.json`
6. Register in `~/.claude/domains.json`
7. `git init`

## Additional Ideas

- **Chassis contract doc.** Explicitly document what chassis skills expect from a vault — required files, required sections, required frontmatter. Currently implicit across 13 skill files.
- **Validation recipe.** `just validate` checks that all chassis requirements are met. Catches drift and incomplete setup.
- **Template versioning.** Record the template commit hash at vault creation time. Enables diffing existing vaults against the current template to see what's drifted in the chassis.
- **Lift vault utility scripts to global.** Both vaults currently have near-identical Python scripts in `meta/scripts/` — `lint.py`, `tag_audit.py`, `stats.py`, `review.py`, `audit_stats.py` — that differ only in their path constants. The same pattern that lifted `relay-status.py` into a global `scripts/status.py` (reading `domains.json` to resolve vaults) should apply here: a single global script per utility that accepts a domain name and resolves paths from the registry. This eliminates duplication, keeps vault-local Justfiles thin (just forwarding to the global script), and means new domains get all utilities for free without porting scripts. The per-vault copies can remain as a fallback for domain-specific overrides (e.g., the atelier's lint excludes `local/exercises/`), but the default path should be global.

## Related

- [[Quest - Build context-domain template repo]]
- [[Quest - Adapt the Data Relay model to new domains]] (predecessor quest — stood up the atelier manually)
- [[multi-vault-feasibility]]
