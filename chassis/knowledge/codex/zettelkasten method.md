---
type: codex
description: Overview of the Zettelkasten method and its influence on the Data Relay's zet workflow.
tags:
  - codex
  - knowledge-management
sources:
  - "https://zettelkasten.de/overview/"
  - "https://en.wikipedia.org/wiki/Zettelkasten"
  - "https://www.soenkeahrens.de/en/takesmartnotes"
related:
created_at: 2026-02-08
---

## What it is

Zettelkasten (German: "slip box") is a personal knowledge management method developed by sociologist [Niklas Luhmann](https://en.wikipedia.org/wiki/Niklas_Luhmann). Luhmann used it to produce over 70 books and 400 scholarly articles across a career spanning decades. The system centers on atomic, interlinked notes that build a network of ideas over time.

The core principles:

- **Atomicity.** Each note captures one idea, clearly and completely. A note should be understandable on its own without requiring its parent context.
- **Connectivity.** Notes link to other notes. The value of the system is in the connections, not the individual entries. A note that links to nothing is a dead end.
- **Emergence.** Structure is not imposed top-down. It emerges bottom-up from the links between notes. Clusters of densely connected notes reveal topics and themes organically.

## How Luhmann's system worked

Luhmann maintained a physical slip box with index cards. Each card had a unique identifier and was filed behind related cards using a branching numbering scheme (1, 1a, 1a1, 1b, 2, etc.). He maintained a separate index of entry points into the network — a handful of keywords pointing to particularly important or well-connected cards.

The key insight was that the slip box was not an archive. It was a *conversation partner*. By following links between cards, Luhmann could surface unexpected connections between ideas from different domains and time periods. See [Communicating with Slip Boxes](https://zettelkasten.de/communications-with-zettelkastens/) for Luhmann's own description of this dynamic.

## The modern digital adaptation

Digital tools (Obsidian, Roam, Logseq, etc.) preserve the core principles while removing physical constraints:

- **Wikilinks** replace the numbering scheme. `[[note title]]` creates a bidirectional connection.
- **Backlinks** make the graph navigable in both directions — you can see not just what a note links *to*, but what links *to it*.
- **Graph views** visualize the network structure that was previously only in Luhmann's head.
- **Search** supplements the index. Entry points are still valuable (see: maps), but you're no longer limited to them.

## Influence on the Data Relay

The Data Relay's [[organization#Zet Workflow|zet workflow]] is a direct adaptation:

- `inbox/` is the capture stage — raw notes enter the system here, equivalent to Luhmann writing a new card.
- `evergreens/` holds notes that have been refined and approved — the equivalent of a card earning its permanent place in the slip box.
- `maps/` serve the role of Luhmann's index — curated entry points into clusters of related notes, not exhaustive catalogs but starting points for exploration.

The main departure from pure Zettelkasten is the review gate. Luhmann filed cards directly; here, notes pass through a staging area before promotion. This makes sense for a collaborative system where two authors (March and Claude) contribute with different levels of trust.

## Key reference

Soenke Ahrens' [*How to Take Smart Notes*](https://www.soenkeahrens.de/en/takesmartnotes) is the most widely recommended introduction to the method, translating Luhmann's academic workflow into practical advice for writers, students, and knowledge workers.
