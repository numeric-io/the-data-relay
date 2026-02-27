---
type: codex
description: A tooling evolution pattern — build domain-specific first, prove the interface through use, then generalize via a shared registry.
tags:
  - codex
  - inbox
  - code-design
sources:
  - "https://www.sandimetz.com/blog/2016/1/20/the-wrong-abstraction"
  - "https://overreacted.io/goodbye-clean-code/"
related:
  - "[[tigerstyle]]"
created_at: 2026-02-21
---

# Prove Specific, Then Lift to General

A pattern for evolving tooling and abstractions: build a domain-specific implementation first, prove the interface through real use, then generalize only when the shape is settled and a second consumer appears.

## The Pattern

```
1. Build specific   →  Single-domain script, hardcoded paths, one consumer.
2. Prove through use →  Run it in production. Discover edge cases. Refine the interface.
3. Lift to general   →  Extract the proven interface into a multi-domain tool via a shared registry.
```

The key insight is that **step 2 is load-bearing**. Skipping it — designing for generality upfront — risks abstracting over the wrong axis. You don't know what the right interface is until you've used the wrong one for a while.

## Case Study: `status.py`

The Data Relay vault started with `scripts/relay/status.py` — a single-purpose script that parsed relay-specific tracking files and rendered a status tree. It hardcoded the vault path, knew about relay's specific note types, and output to relay-specific locations.

After weeks of use, the interface stabilized: read tracking directories, parse frontmatter, render a tree or mermaid graph. At that point, generalizing was cheap:

1. Replace the hardcoded vault path with a lookup from `~/.claude/domains.json` (the registry).
2. Make the domain name an optional CLI argument (show all when omitted).
3. Parameterize the tree header with the domain name.

The same lift happened for `search.sh` in the same session. Both scripts went from relay-specific to multi-domain with minimal structural change — because the interface was already right.

## Why It Works

- **Premature generalization abstracts over the wrong axis.** You can't know which parts vary until you have a second concrete case. With one domain, "what's domain-specific vs. general?" is a guess. With two, it's obvious.
- **The registry enables cheap generalization.** A shared config file (`domains.json`) that maps names to paths means "lift to general" is mostly "replace a hardcoded path with a lookup." The registry is the force multiplier.
- **Specific code is easier to debug and understand.** While it's domain-specific, there are no indirection layers, no plugin interfaces, no config-driven behavior. The code does what it says.

## The Anti-Pattern: Generalize First

The temptation is to design a "framework" that handles all domains from day one. This fails because:

- You over-engineer for cases that may never materialize.
- The abstraction boundary is in the wrong place (you haven't discovered where the real variation is).
- The framework becomes load-bearing before it's proven, making changes expensive.

## When to Lift

Good signals that it's time to generalize:

- **A second consumer appears.** The atelier vault needed the same status/graph tooling. That's the trigger.
- **The interface has been stable for multiple sessions.** If you're still changing the specific version, it's not ready.
- **The lift is a small diff.** If generalizing requires a rewrite, the abstraction boundary is wrong — go back to step 2.

## Relationship to TigerStyle

This connects to [[tigerstyle]]'s principle of **minimal abstractions**: "Use only a minimum of excellent abstractions but only if they make the best sense of the domain. Abstractions are never zero cost." The "prove specific first" pattern is how you discover whether an abstraction makes the best sense of the domain — by living without it long enough to know what the right one is.
