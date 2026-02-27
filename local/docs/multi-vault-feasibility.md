---
type: doc
description: Feasibility analysis for extending the Data Relay model to art studies, game development, and story writing via context domains.
tags:
  - inbox
  - knowledge-management
  - meta
project:
created_at: 2026-02-12
---

# Multi-Vault Feasibility — Context Domains for Non-Technical Pursuits

## Summary

Can the Data Relay's structural model — an Obsidian vault with Claude Code skills, a note maturity workflow, and bounded hierarchy tracking — extend to non-technical pursuits? This doc analyzes three candidates: **art studies** (active, priority), **game development** (aspirational), and **story writing** (aspirational, connected to game dev).

**Verdict: Feasibility is high.** ~70% of infrastructure transfers directly. The remaining ~30% is domain configuration — tags, specialized artifact types, Claude's role — design work, not structural innovation.

Each pursuit gets its own vault. One niche per vault. Each vault is a **domain vault** — the Obsidian vault assigned to a context domain, with its own conventions, CLAUDE.md, and Claude Code skills, loaded on demand via the `/domain` skill.

---

## The Vault Chassis — What Transfers to Any Context Domain

The Data Relay is two layers: a **structural framework** and a **domain configuration**. The framework is domain-agnostic and constitutes the reusable "vault chassis."

```mermaid
graph TB
    subgraph Chassis["Vault Chassis (domain-agnostic)"]
        H[Hierarchy<br>missions → operations →<br>projects → quests → TODOs]
        M[Note Maturity<br>inbox → notes/codex → evergreens]
        W[Working Memory<br>commentary · garden]
        T[Templates + Frontmatter]
        R[Review Workflow<br>inbox tag → review → promote]
        S[Chassis Skills<br>domain-* prefix<br>~12 skills, domain-aware]
        A[Audit Logging]
        TG[Tagging System<br>subject + status + workflow]
    end

    subgraph Config["Domain Configuration (per vault)"]
        ST[Subject Tags]
        AT[Specialized Artifact Types]
        SS[Domain-Specific Skills<br>relay-*, gallery-*, etc.]
        CR[Claude's Collaboration Role]
        OT[Organization Taxonomy]
    end

    Chassis --> Config
```

### Transfers directly

| Component | Notes |
|-----------|-------|
| **Hierarchy** (missions → operations → projects → quests → TODOs) | Universal. Every pursuit has long-term goals, medium-term efforts, concrete projects, and short-term objectives. |
| **Note maturity workflow** (inbox → notes/codex → evergreens) | Universal. The codex/note heuristic ("could a stranger use this?") works in any context domain. |
| **Working memory** (commentary, garden) | Universal. Claude's observations and half-formed ideas are valuable regardless of domain. |
| **Templates with frontmatter** | Universal structure. Core fields (type, description, tags, created_at) are domain-agnostic. Domain vaults add `type: domain` to their CLAUDE.md frontmatter. |
| **Review workflow** (inbox tag → review → promote) | Universal. Notes need staging before promotion. |
| **Chassis skills** (`domain-*`) | ~12 skills are structural and work with any domain vault. See [Skill Architecture](#skill-architecture). |
| **Audit logging** | Universal. Convention-based path: `<vault_path>/logs/skill_audit.jsonl`. |
| **Tagging system** | Structure transfers. Subject tags are domain-specific. |
| **Flat files** (missions, operations, projects, quests, TODO, garden, commentary) | Universal tracking infrastructure. |

### Needs adaptation per context domain

| Component | What changes |
|-----------|-------------|
| **Subject tags** | Entirely domain-specific. |
| **Specialized artifact types** | `snippets/` and `impls/` are code-specific. `docs/` adapts but shifts meaning. Domains may introduce new types. |
| **Domain-specific skills** | Skills for domain-specific artifacts (e.g., `relay-snippet` for code, `gallery-study` for art annotations). These use the vault's skill prefix. |
| **Claude's collaboration role** | Different per domain. Described in each vault's CLAUDE.md. |
| **Organization taxonomy** | `organization.md` needs domain-specific note type definitions. |

### Gets dropped (per context domain)

| Component | Why |
|-----------|-----|
| **Snippets** (as code files) | Code-specific format. Replaced with domain equivalents where needed. |
| **Impls** (code-level plans) | Code-specific. Game dev retains; art and story writing drop. |
| **Coding principles** (TigerStyle, etc.) | Live in global CLAUDE.md, not vault CLAUDE.md. Wouldn't apply to non-technical vaults. |

---

## Skill Architecture

Skills are split into two categories based on whether they're domain-agnostic or domain-specific.

### Chassis skills (`domain-*`)

Domain-agnostic skills that work with any domain vault. They resolve the active domain's vault path dynamically and read/write to the appropriate locations. Prefixed with `domain-` to make the interaction boundary clear.

**Location:** `~/configs/minimal/robots/skills/` (dotfiles), symlinked to `~/.claude/skills/`.

| Skill | Description |
|-------|------------|
| `domain-comment` | Append to the active domain's commentary log. |
| `domain-codex` | Write a codex entry to the active domain. |
| `domain-note` | Write a draft note to the active domain's inbox. |
| `domain-garden` | Append an idea to the active domain's garden. |
| `domain-quest` | Create or update a quest in the active domain. |
| `domain-focus` | Anchor the session to a quest in the active domain. |
| `domain-reflect` | Reflect on session work and propose entries for the active domain. |
| `domain-tracker` | Show status of tracked items in the active domain. |
| `domain-context` | Orient on current missions, projects, and operations from the active domain. |
| `domain-lookup` | Search the active domain's vault for notes on a topic. |
| `domain-review` | Surface notes pending review in the active domain. |
| `domain-todo` | Add a task to the active domain's TODO list. |

### Domain-specific skills (`<prefix>-*`)

Skills unique to a particular domain vault, handling artifacts or workflows that don't generalize. These live in their respective vault's `skills/` directory and use the vault's skill prefix.

**Location:** `~/vaults/<vault>/skills/` (per vault), symlinked to `~/.claude/skills/`.

Examples:
- `relay-snippet` — Code snippets (Data Relay only, code-specific format).
- `relay-doc` / `relay-doc-list` / `relay-doc-search` — Design documents (Data Relay only, code/design-specific semantics).
- `relay-impl` — Implementation plans (Data Relay only, code-level plans).
- `gallery-study` — Study annotations (art vault only, technique + practice notes).

### Active domain resolution

Chassis skills need to know which domain vault to target. The active domain is passed as the **first argument** to every chassis skill invocation.

```mermaid
graph LR
    H[SessionStart hook<br>load-domain.sh] -->|injects domain name<br>+ vault path| C[Claude<br>knows active domain]
    C -->|"domain + path + args"| S1[domain-comment]
    C -->|"domain + path + args"| S2[domain-codex]
    C -->|"domain + path + args"| S3[domain-quest]
    C -->|"domain + path + args"| SN[...]
```

The SessionStart hook loads domain conventions at session start and includes both the domain name and vault path in the injected context. Claude passes both as the first two arguments when invoking a chassis skill:

- `/domain-comment data-relay ~/vaults/the_data_relay My observation` — domain + path + content
- `/domain-codex atelier ~/vaults/atelier Color theory basics` — domain + path + content
- `/domain-review data-relay ~/vaults/the_data_relay` — domain + path, no additional arguments

Each chassis skill uses the vault path directly — no file reads or registry lookups needed at invocation time. This eliminates both breadcrumb files and per-skill `domains.json` reads.

### Migration path from `relay-*` to `domain-*`

The existing `relay-*` skills will be replaced by `domain-*` chassis skills plus a small set of relay-specific skills. The migration:

1. Build the `domain-*` chassis skills in dotfiles, parameterized on active domain.
2. For each `relay-*` skill, determine if it's chassis (generalizable) or domain-specific.
3. Chassis skills: the `domain-*` version replaces the `relay-*` version. Remove the old symlink.
4. Domain-specific skills (e.g., `relay-snippet`): keep in the Data Relay's `skills/` directory.
5. Update the global CLAUDE.md's Critical Reminders and Context Domains section to reference `domain-*` skills.
6. Update each vault's CLAUDE.md to reference the new skill names.

---

## Art Studies Vault — Detailed Analysis

### Fit assessment: Strong

March has studied art for several years with an already-organized practice. Claude's role is **knowledge organizer** — capture and structure what March learns, not active tutoring. This maps cleanly to the context domain model.

### Artifact type mapping

| Relay concept | Art studies equivalent | Status |
|---------------|----------------------|--------|
| **Codex** | Technique notes — anatomy, color theory, perspective, composition, media-specific knowledge. Transferable: "could a stranger use this?" | Transfers directly |
| **Notes** | Study reflections, practice insights, self-critiques. Grounded in personal experience. | Transfers directly |
| **Docs** | Study plans, curriculum outlines, course notes. | Adapts (meaning shifts to "study plan") |
| **Snippets** | **Studies** — preserved study pieces with technique annotations. Companion `.md` files annotating visual work. | New type needed |
| **Impls** | — | Dropped |
| **Garden** | Artistic ideas, project concepts, visual experiments to try. | Transfers directly |
| **Commentary** | Claude's observations on study patterns, technique connections, progress. | Transfers directly |
| **Resources** | Artist references, tutorial links, course materials, book notes. | Transfers directly |

### The visual artifact problem

Art study's primary artifacts are images, not text. The skill workflow is text-native.

**Recommendation: text-only capture as default, hybrid for select notes.** The vault captures *knowledge about* art (technique notes, study logs, references), not the art itself. Visual artifacts live elsewhere (iPad, reference folders, portfolio). Some notes may embed images for context (e.g., a codex entry on color theory with a diagram), but the vault isn't a gallery.

This plays to the context domain model's strengths and avoids turning the vault into an asset management system.

### Proposed hierarchy

```
Mission: Become a skilled visual artist
  ├── Operation: Master figure drawing
  │     └── Project: 100 heads challenge
  ├── Operation: Develop color intuition
  │     └── Project: Plein air color studies series
  └── Operation: Learn digital painting workflows
        └── Project: Procreate portrait series
```

### Claude's role

Knowledge organizer:
- Capture technique breakdowns as codex entries after study sessions
- Maintain study logs and track progress across operations
- Cross-link related concepts (lighting ↔ color theory ↔ rendering)
- Surface connections between techniques being studied
- Track curriculum progress via quests
- Commentary on study patterns and knowledge gaps

Not: critiquing artwork, generating references, or active tutoring.

### Skill adaptation

| Current skill | Art vault equivalent | Notes |
|---------------|---------------------|-------|
| `relay-snippet` | **New: `gallery-study`** | Study annotation files — technique notes + what was practiced. Propose-then-act. Domain-specific. |
| `relay-impl` | Dropped | — |
| All chassis skills (`domain-*`) | Reused as-is | Resolve to art vault path automatically. No forking needed. |

### Integration with existing system

The vault doesn't replace March's existing art study setup — it's the **Claude-accessible knowledge layer**.

- **Existing system**: practice happens here — studies, references, portfolio.
- **Art vault**: knowledge extracted from practice — technique codex, study logs, progress tracking, curriculum planning.

---

## Creative Projects Vault — Game Dev + Story Writing (Sketch)

### The connection problem

Game dev and story writing are connected (narrative-driven games) but March wants one niche per vault. Options:

1. **Single vault** covering both. Downside: "creative projects" is a category, not a niche.
2. **Game dev vault with narrative subdomain**. Downside: privileges game dev as the container.
3. **Separate vaults with cross-references**. Downside: friction when work overlaps.

**Recommendation: Defer.** Neither pursuit is active. The shape of the work will reveal whether they're one vault or two. Premature separation or merging both create structural debt.

### Game dev — what transfers well

Closest to the Data Relay. Nearly everything maps:
- Codex → engine patterns, algorithm notes, design pattern references
- Snippets → shader code, gameplay logic (domain-specific skill, like `relay-snippet`)
- Docs → game design documents (GDD), technical design docs
- Impls → implementation plans for game systems

Unique additions: **playtest logs**, **design journals**, narrative design artifacts.

### Story writing — what needs rethinking

Departs most from the context domain model:
- **World-building bibles** are living documents that evolve, not static docs
- **Character sheets** are a new artifact type
- **Scene drafts / chapters** are the primary creative output
- **Plot outlines** are more mutable than docs

The maturity path changes: `draft → revision → revision → ... → final`, not `inbox → review → promote`. This is a fundamental workflow difference.

Claude's role shifts to: brainstorming partner, consistency checker, structural editor, world-building reference engine.

---

## Key Design Decisions

### Resolved: Terminology — "context domains"

- **Context domain**: Canonical term in docs and prose for a vault ecosystem with its own conventions, skills, and CLAUDE.md.
- **Domain**: Short form used in skill names, commands, and config (`/domain`, `domains.json`).
- **Domain vault**: The Obsidian vault assigned to a context domain. Identified by `type: domain` frontmatter in its CLAUDE.md.

### Resolved: Global CLAUDE.md scaling via `/domain` skill

**Problem**: The global `~/.claude/CLAUDE.md` had the full Data Relay section (~80 lines). Adding sections for each vault would bloat it.

**Solution**: A `/domain <name>` skill that loads a vault's CLAUDE.md on demand.

- **Inside a domain vault** (CLAUDE.md has `type: domain` frontmatter): Project CLAUDE.md auto-loads. No `/domain` call needed.
- **Inside a non-domain project** (CLAUDE.md exists but no `type: domain`): Auto-invoke `/domain data-relay`.
- **No CLAUDE.md at all**: Auto-invoke `/domain data-relay`.
- **Global CLAUDE.md is lean**: Universal content only — identity, general working patterns, coding principles, March-isms. A "Context Domains" section with pointer to `/domain` and the registry.
- **Each vault's CLAUDE.md is self-contained**: Full conventions, rules, artifact types, skill descriptions.
- **`/domain` with no args**: Lists available context domains from the registry.

**Implementation details:**
- Domain registry: `~/configs/minimal/robots/domains.json`, symlinked to `~/.claude/domains.json`.
- `/domain` skill: `~/configs/minimal/robots/skills/domain/skill.md`, symlinked to `~/.claude/skills/domain`.
- Detection: `type: domain` frontmatter in project CLAUDE.md.
- Default domain loaded automatically via SessionStart hook (`~/.claude/scripts/load-domain.sh`).
- Default domain rule is in Critical Reminders of the global CLAUDE.md for maximum visibility.

Benefits: scales to N vaults without global file growth; explicit mode switching; conventions maintained in one place per vault.

### Resolved: Skill architecture — chassis vs domain-specific

Skills split into two categories:
- **Chassis skills** (`domain-*`): Domain-agnostic, resolve the active vault path dynamically. Live in dotfiles (`~/configs/minimal/robots/skills/`), symlinked globally. 12 skills covering commentary, codex, notes, quests, garden, tracking, lookup, review, focus, reflect, todo.
- **Domain-specific skills** (`<prefix>-*`): Unique to a particular vault. Live in the vault's `skills/` directory, symlinked globally. Examples: `relay-snippet` (code snippets), `relay-doc` / `relay-impl` (design docs and implementation plans), `gallery-study` (art annotations).

Active domain resolution uses **argument passing** — Claude passes the domain name and vault path (both from session context injected by the SessionStart hook) as the first two arguments to every chassis skill. No file reads, breadcrumb files, or session keying needed. See [Skill Architecture](#skill-architecture) for details.

The `domain-` prefix makes the interaction boundary clear at a glance — `/domain-comment` writes to the active domain, `/relay-snippet` writes to the Data Relay specifically.

### Resolved: Skill naming and namespacing

- Chassis skills: `domain-*` prefix (e.g., `domain-comment`, `domain-codex`).
- Domain-specific skills: vault prefix (e.g., `relay-snippet`, `gallery-study`).
- `/domain` skill: meta-skill for loading context and listing domains.

All skills coexist in `~/.claude/skills/` via symlinks. The `skill_prefix` field in `domains.json` documents the domain-specific namespace.

### Resolved: Audit log path — convention-based

Every domain vault uses `logs/skill_audit.jsonl` by convention. Not configured per domain in the registry. Convention over configuration — simpler, no per-domain config needed.

### Resolved: Symlink infrastructure

Two mechanisms for creating symlinks:
- **Dotbot** (`~/configs/minimal/install.conf.yaml`): Handles fresh system installs. Domain registry, chassis skills, and scripts included in the link section.
- **Justfile** (`~/configs/minimal/Justfile`): `install-claude` command for ad-hoc re-linking.

Per-vault domain-specific skills (e.g., `relay-snippet`) are managed by each vault's own Justfile. The dotfiles Justfile manages global infrastructure (domain registry, chassis skills, scripts).

### Resolved: Session keying via $PPID

`$PPID` (the parent process ID) is the Claude Code Node.js process PID — identical across hooks, statusline commands, and Bash tool invocations within a single session. Verified empirically. Session state files are keyed as `~/.claude/state/<key>-$PPID`. See [[claude code ppid as session identifier]] for full documentation.

Used for session state (e.g., quest anchoring via `~/.claude/state/quest-$PPID`). Not needed for domain resolution — chassis skills receive the domain name as an argument directly from Claude.

### Open: Cross-vault references

Obsidian doesn't support cross-vault wikilinks. Options:
- Plain text references — human-readable but not clickable
- Obsidian URI links — clickable but ugly in source
- Accept vaults as independent knowledge islands with occasional prose cross-references

### Open: Review workflow scope

Per-vault review (independent `scripts/review.py` per vault) or unified review (one script scanning all vaults)? Per-vault is simpler. Unified is more convenient for cross-domain review sessions.

### Open: Vault naming

Each vault needs identity-anchoring names like "the Data Relay." Candidates:
- Art vault: "the Gallery," "the Studio," "the Atelier"
- Creative projects: "the Forge," "the Workshop"

---

## Further Functionality to Explore

Claude Code features that could deepen the context domain system beyond what's currently implemented.

### Obsidian MCP server / CLI tooling

An MCP server would give Claude structured, typed tools for vault operations — query by tag, resolve wikilinks, list backlinks, search frontmatter fields — instead of the current pattern of raw file parsing via grep and skills. Community Obsidian MCP servers exist.

Separately, there's an Obsidian CLI tool worth evaluating for March's own use. If it exposes vault operations (search, create, link) via the command line, Claude could use it too — either directly through Bash or wrapped in an MCP server. This could replace the hand-rolled file parsing in chassis skills with something maintained upstream.

**Why it matters:** Skills currently do fragile text parsing (grep for frontmatter fields, regex for wikilinks). A structured API layer — whether MCP or CLI — would make vault operations reliable instead of best-effort. It also opens up operations that are hard to do with file parsing alone, like transitive backlink resolution or tag-aware search with frontmatter filtering.

### Per-project memory as domain memory

Each domain vault already gets its own Claude Code project memory at `~/.claude/projects/<path>/memory/`. This could be used more intentionally as a domain-specific persistent scratchpad — things like "last time we worked on X, we left off at Y" or accumulated heuristics specific to that domain.

A `/domain-remember` skill (or a general `/remember` that routes to the active domain's project memory) would give March a direct way to persist cross-session context without creating a full vault note. The distinction: vault notes are reviewed artifacts; project memory is working state that helps Claude pick up where it left off.

**Why it matters:** Currently, session continuity depends on Claude re-reading vault notes and CLAUDE.md at session start. Per-domain memory would capture the *informal* context that doesn't belong in notes but matters for effective collaboration — preferences discovered during work, recurring gotchas for a specific domain, session-to-session continuity hints.

### Custom agents as domain launchers

The `--agent` flag lets you define named agent configurations. A domain could register its own agent config, so `claude --agent data-relay` or `claude --agent atelier` directly launches a session with the right domain context, persona, and tool set — without relying on `domains.json` + cwd detection + SessionStart hook.

This would be a more direct entry point than the current pattern: launch Claude → hook detects cwd → loads domain. Instead: launch with intent → domain is the intent.

**Why it matters:** The current domain detection relies on being inside a domain vault's directory. When working in a non-vault project (e.g., a Numeric codebase), the default domain loads, and switching requires `/domain <name>`. Custom agents would let March launch domain-specific sessions from anywhere — `claude --agent data-relay` from any terminal, no directory dependency. This also opens the door to domain-specific agent personas (e.g., the art vault agent could have a different collaboration style than the Data Relay agent).

### Pre/PostToolUse hooks for convention enforcement

Hooks that fire before or after specific tool invocations. A domain vault could use a PostToolUse hook on `Write` to validate that any file written to `codex/` or `inbox/` has the `inbox` tag in frontmatter. This is a paired assertion — the skill instructions say "tag with inbox," the hook *verifies* it.

Per-vault project settings (`.claude/settings.json`) could define domain-specific hooks that only fire when working inside that vault. The global SessionStart hook handles cross-project domain loading; per-vault hooks handle domain-specific guardrails.

**Why it matters:** Convention compliance currently depends on Claude following instructions correctly. Hooks would turn soft conventions into hard checks — catching mistakes at write time rather than during review. The TigerStyle principle of paired assertions applied to the vault itself.

---

## Implementation Phases

### Phase 0: `/domain` skill + global CLAUDE.md slim-down (implemented)

See [[domain-skill-claude-md-slimdown]] for the full implementation plan.

1. Built the `/domain` skill in `~/configs/minimal/robots/skills/domain/skill.md`.
2. Created `~/configs/minimal/robots/domains.json` as the context domain registry.
3. Slimmed the global CLAUDE.md — extracted the Data Relay section, replaced with Context Domains pointer.
4. Added `type: domain` frontmatter to the Data Relay's CLAUDE.md.
5. Added symlinks to dotbot config and created dotfiles Justfile with `install-claude`.
6. Added default domain rule to Critical Reminders.
7. SessionStart hook (`load-domain.sh`) auto-loads domain context.

### Phase 0.5: Skill generalization (implemented)

1. Built 12 `domain-*` chassis skills in `~/configs/minimal/robots/skills/`, each accepting domain name and vault path as the first two arguments (both injected by SessionStart hook).
2. Migrated existing `relay-*` skills: 12 chassis skills replaced by `domain-*`; 5 domain-specific skills stay in the vault (`relay-snippet`, `relay-doc`, `relay-doc-list`, `relay-doc-search`, `relay-impl`).
3. Updated global CLAUDE.md, Data Relay CLAUDE.md, and README.md to reference new skill names.
4. Updated dotbot config and Justfile for chassis skill symlinks.
5. Removed old `relay-*` skill directories and symlinks for promoted skills.
6. Optimized domain resolution: SessionStart hook injects vault path directly — no per-skill `domains.json` reads.

### Phase 1: Art Studies Vault (implemented)

1. Resolved open decisions — vault name ("the Atelier"), skill prefix (`atelier`), domain-specific skills deferred.
2. Designed the vault — art-specific subject tags, exercise system coexisting with chassis types, Claude as knowledge organizer.
3. Stood up the chassis — 8 flat files, 6 directories, 3 templates, CLAUDE.md, organization.md, README.md.
4. Domain-specific skills deferred — chassis skills (`domain-*`) work automatically. `atelier-study` and others will be added as workflows demand.
5. Updated `domains.json` — added `organization.md` to orientation files.
6. Seeding with existing knowledge deferred — to be done as art study sessions generate content.
7. Smoke tested — `/domain-tracker`, `/domain-lookup`, `/domain-comment` all verified against the atelier vault.

### Phase 2: Creative Projects Vault (deferred)

Wait until game dev or story writing begins in earnest. The context domain pattern and vault chassis will already be proven.
