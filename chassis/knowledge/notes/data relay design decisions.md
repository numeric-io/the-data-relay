---
type: note
description: Log of key design decisions made during the initial scaffolding of the Data Relay vault.
tags:
  - meta
maps:
links:
created_at: 2026-02-08
---

## Context

This note captures the design decisions made during the initial setup of the Data Relay. These are worth recording because they encode the *why* behind the vault's structure — useful for revisiting when the system evolves.

## Decisions

### Flat files vs. directories

Note types are split by natural cardinality. Types that are bounded by design (few items at a time) live as sections in a single root-level `.md` file: [[missions]], [[operations]], [[projects]], [[quests]], [[goals]], [[tools]], [[TODO]], [[garden]]. Types that grow unboundedly or have substantial per-entry content get their own directory: `codex/`, `maps/`, `dashboards/`, `evergreens/`, `inbox/`, `resources/`.

**Why:** A `missions/` directory with 2 files is harder to scan than a `missions.md` with 2 sections. Flat files match bounded cardinality. Directories earn their overhead only when the content inside them justifies individual files.

### The `inbox` tag as a review queue

All Claude-written notes carry the `inbox` tag regardless of where they live in the vault. A codex entry in `codex/` and a draft in `inbox/` both surface in the same review queue. March removes the tag after review.

**Why:** Location encodes *type* (what the note is). The tag encodes *workflow state* (whether it's been reviewed). Decoupling these means Claude can write directly to the correct location without sacrificing the review gate.

### Wikilinks for notes, backtick code spans for directories

References to notes use `[[wikilinks]]`. References to directories use backtick code spans (`inbox/`, `codex/`). Directories are not notes and should not be wikilinked.

**Why:** Wikilinks participate in Obsidian's graph view and backlink tracking. Directories don't. Wikilinks on directories would create dead links and pollute the graph.

### The datastore boundary

The Data Relay is a subset of March's broader knowledge system. Personal notes (journals, inspirations, curricula) live in a separate vault called the datastore. Only collaboration-relevant content lives here.

**Why:** Shared context has a cost. Every note in the relay is something that might be read, referenced, or reasoned about in collaboration. Keeping the scope tight preserves signal quality.
