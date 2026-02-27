---
type: draft
description: Domains beyond software engineering where a relay-style customized second brain would prove valuable — and a note-to-self about game development and graphic novels.
tags:
  - inbox
  - knowledge-management
maps:
links:
created_at: 2026-02-10
---

# Domain-Customized Second Brains

The Data Relay works because every structural decision maps to a specific property of how March works — the codex/note split, the review queue, the garden, the commentary log, the skill audit trail. Generic PKM tools optimize for breadth across any domain. A customized system optimizes for depth in a specific territory. That specificity is the entire point.

This note catalogs other domains where the same approach — a second brain whose structure mirrors the shape of the domain's knowledge — would pay off. The common criteria:

1. **High knowledge generation rate during work.** The work itself produces insights worth capturing.
2. **Mixed knowledge types.** Some transferable (codex-shaped), some grounded in personal experience (note-shaped).
3. **Iterative refinement.** Ideas mature over time and benefit from staging before promotion.
4. **Domain-specific taxonomy.** Generic tags don't capture the territory.
5. **Compound returns.** Captured knowledge makes future work better — the tenth entry is more valuable than the first because it can cross-link to the other nine.

## Domains

### Clinical medicine

A practicing physician accumulates two very different kinds of knowledge: medical literature (transferable, codex-shaped) and "what I've seen work in my practice" (personal, note-shaped). A clinical observation about an unusual drug interaction starts in the garden, gets validated across patients, and earns evergreen status when it reliably holds. The review queue maps naturally — a clinical hunch needs vetting before it informs treatment decisions. Tags would map to conditions, medications, patient populations. The failure domain thinking transfers directly: "what can go wrong with this treatment plan?" is the same structural question as "what can break in this pipeline?"

### Research science

Literature knowledge vs experimental observations. Half-formed hypotheses in the garden. Protocols refined over dozens of runs graduating to evergreens. The snippet equivalent is a technique that worked — a specific staining method, a PCR optimization, a statistical approach — worth preserving as a reusable artifact. The spec-first workflow maps to experimental design: refine the protocol document before running the experiment.

### Investment and portfolio management

Market knowledge (codex) vs trade journal (notes). The garden captures emerging theses — a pattern you're starting to notice across sectors but don't have conviction on yet. As conviction builds through research and validation, the idea promotes through the hierarchy. The review queue is critical: an investment thesis needs explicit vetting before capital follows it. Commentary tracks real-time observations about position behavior. The audit log answers "what was I thinking when I entered this position?" — the most valuable question you can answer six months later.

### Legal practice

Case law and statutory knowledge (codex) vs case strategy and courtroom observations (notes). Legal reasoning is inherently about cross-linking — this precedent informs that argument, this statute constrains that strategy. Wikilink structure earns its keep here. The codex/note split maps cleanly: a summary of *Smith v. Jones* is transferable knowledge; "how I used *Smith v. Jones* to win the motion to dismiss" is personal experience.

### Long-horizon creative work

This is the domain most naturally suited to the relay's tiered structure, and the one worth flagging for personal future reference.

The core problem with long-horizon creative projects — writing a novel, composing an album, building a game, developing a graphic novel — is that ideas arrive out of order and mature at different rates. A character detail, a mechanical interaction, a visual motif, a narrative beat — these fragments surface during showers, commutes, and unrelated work. They need a low-friction capture path (the garden) that doesn't demand immediate structure. Over time, some fragments cluster into something coherent and promote into notes. The best ones — the design principles that hold up across iterations — earn evergreen status.

The knowledge types are distinct:

- **Craft knowledge** (codex-shaped): narrative structure theory, game design principles, color theory, panel composition techniques. Transferable — you could hand these to a stranger.
- **Project decisions** (note-shaped): "why I chose this art style," "why this character's arc changed," "why this mechanic was cut." Grounded in personal experience and the specific work.
- **Fragments** (garden): half-formed ideas, visual references, mechanical sketches, dialogue snippets. Not ready for their own note but worth keeping alive.
- **Reusable patterns** (snippet-shaped): a shader technique, a dialogue tree structure, a panel layout that worked particularly well.

The spec-first workflow maps to outlining before drafting, to game design documents before implementation, to storyboarding before inking. The review queue maps to the creative equivalent of code review — stepping back from a draft to evaluate it with fresh eyes before promoting it.

## Note to self

**When (if) I move to develop a game or a graphic novel, build a domain-customized relay for it.** Don't use the Data Relay as-is — it's tuned for technical work. Build a new one with the same philosophy but different structural decisions: different note types (maybe "lore," "mechanic," "scene" instead of "codex," "snippet," "doc"), different tags (genres, themes, systems instead of languages and tools), different review criteria (does this serve the vision? vs is this technically correct?). The relay's value isn't its specific structure — it's the principle of customizing structure to match how knowledge moves through a domain. Apply the principle, not the implementation.

Game development in particular would benefit from the failure domain thinking that emerged from [[fdp-lakehouse-subsystem-taxonomy]]. A game has its own subsystems — rendering, physics, AI, narrative, audio, UI — each with its own failure modes and its own "what's broken?" question. Mapping those early, the way Project Omega mapped the lakehouse subsystems, would be a strong starting point for a game dev relay.
