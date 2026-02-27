---
type: note
description: How the interactive review queue works — from inbox tag to final destination.
tags:
  - meta
maps:
links:
created_at: 2026-02-08
---

# Review Flow

The Data Relay uses an `inbox` tag as a universal review signal. Any note Claude writes — whether to `inbox/` or `codex/` — carries this tag. March reviews tagged notes periodically using `just review`, which invokes `scripts/review.py`.

## How It Works

The script finds all `.md` files with the `inbox` tag in their frontmatter, sorted by modification time (oldest first). For each note it presents two options: open in Helix for editing, or skip. After editing, the script prompts for a disposition based on where the note lives.

### Inbox notes (`inbox/`)

Drafts in `inbox/` are staging-area content that needs a permanent home after review:

1. **Approve** — move to `notes/`, update status to `note`, remove `inbox` tag.
2. **Move to codex** — move to `codex/`, update status to `codex`, add `codex` tag, remove `inbox` tag.
3. **Promote to evergreen** — move to `evergreens/`, update status to `evergreen`, remove `inbox` tag.
4. **Do nothing** — leave the note as-is for a future review pass.
5. **Delete** — remove the file (with confirmation).

### Codex notes (`codex/`)

Knowledge entries in `codex/` stay where they are — the review is about content quality, not placement:

1. **Approve** — remove the `inbox` tag. The note stays in `codex/`.
2. **Do nothing** — leave the note as-is.
3. **Delete** — remove the file (with confirmation).

### Manual tag removal

If March removes the `inbox` tag directly in Helix during editing, the script detects this. For `codex/` notes, it auto-approves and moves on. For `inbox/` notes, it still prompts for a destination — the note needs to move out of the staging area regardless.

## Running

- `just review` — full interactive review session.
- `just review-list` — dry-run listing of what's in the queue, without opening Helix.

## Design notes

The `inbox` tag is decoupled from file location. Location determines type (`inbox/` = draft, `codex/` = knowledge entry), while the tag determines workflow state (reviewed or not). This means the review queue is a single flat list across directories — no need to check multiple places. See the [[organization#Zet Workflow|Zet Workflow]] section for the full note lifecycle.
