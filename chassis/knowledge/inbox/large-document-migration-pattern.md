---
type: draft
description: A methodology for migrating large, monolithic documents section by section using a WIP file and decision log.
tags:
  - inbox
  - knowledge-management
maps:
links:
created_at: 2026-02-17
---

## Pattern: WIP file + decision log

When migrating a large, monolithic document — breaking it into smaller notes, extracting sections, reorganizing structure — work through it section by section using two temporary artifacts:

1. **WIP file** — A copy of the original that accumulates edits as you go. Each section is reviewed and its changes applied to this file. The original stays untouched until the full review is complete, then the WIP replaces it in a single swap.
2. **Decision log** — A plain-text log recording each section's disposition and rationale. Every entry captures: section name, decision (keep / remove / extract / reorganize), and why.

### Why this works

- **Resumable across sessions.** The decision log is the resumption point. If work is interrupted, the next session reads the log to see where things left off — no repeated decisions, no lost context.
- **Reversible until commit.** The original file is untouched throughout. If the migration goes sideways, abandon the WIP and start fresh.
- **Forces explicit decisions.** Every section gets a recorded verdict. This prevents the common failure mode of large refactors: silently dropping content that "seemed unimportant" but turns out to matter later.
- **Produces a useful artifact.** The decision log itself is worth keeping after the migration. It documents _why_ the document ended up the way it did — useful when future-you wonders where a section went.

### The flow

```
1. Create WIP copy + empty decision log
2. For each section in the original:
   a. Read it together
   b. Decide: keep in place / extract to new note / remove / reorganize
   c. Log the decision with rationale
   d. Apply the change to the WIP
3. When all sections reviewed: swap WIP → original
4. Keep the decision log as reference
```

### Observed patterns

From the [[Quest - edit and refine art learning path|art learning path migration]] in the [[atelier]]:

- **Most content is extraction, not deletion.** The dominant outcome was content moving to a better home (maps, standalone notes, codex stubs) rather than being removed. The monolithic file was trying to be too many things at once.
- **Extraction creates linking opportunities.** Each extracted section becomes a note that can be wikilinked from the original and cross-linked elsewhere. The document gets shorter but the knowledge graph gets richer.
- **The decision log enables multi-session work.** The art learning path migration spanned three sessions. Without the decision log, session 2 would have required re-reviewing everything from session 1.
