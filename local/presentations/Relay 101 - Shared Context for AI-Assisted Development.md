---
type: presentation
description: Presentation on the context domain workflow — spec-driven AI development with persistent shared context between human and AI.
tags:
  - inbox
  - meta
audience: numeric engineering
project:
created_at: 2026-02-27
presented_at:
---

# Relay 101
## Shared Context for AI-Assisted Development

---

## Preamble: Spec-Driven Development in the Age of AI

Two artifacts are worth holding on to:

1. **Detailed code design specs** — the *what* and *why* of a system before code exists.
2. **Direct code-level plans** — mapping out file paths, function signatures, type shapes, and design decisions before implementation.

These are durable artifacts that capture the thinking behind the code. In my experience, when sufficiently scoped, they almost map 1:1 to what code Claude will generate. I can see it in my mind, and come back and see the generated code matches the mental image.

<!-- Speaker note: The spec is the contract. The impl plan is the blueprint. Together they make AI-assisted development reproducible and auditable. -->

---

## What Is a Context Domain?

A **context domain** is a shared knowledge base — an Obsidian vault with structured read/write access for both human and AI via Claude Code.

- Persistent across sessions (survives context window limits)
- Structured by type (docs, specs, impl plans, codex entries, snippets)
- Queryable and cross-linked

<!-- Speaker note: Think of it as shared memory that doesn't evaporate when the conversation ends. -->

---

## The Artifact Types

| Type | Purpose |
|------|---------|
| **doc** | Design specs, architecture overviews |
| **impl** | Code-level plans — files, types, wiring |
| **snippet** | Elegant patterns worth preserving |
| **codex** | Standalone knowledge notes |
| **commentary** | AI's running log of observations |

Each type has a template, a skill to invoke it, and clear rules for when it's created.

---

## The Skill System

Two layers of skills:

**Chassis skills** (`/domain-*`) — work with any domain vault.
- `/domain-comment`, `/domain-codex`, `/domain-lookup`, `/domain-reflect`

**Domain-specific skills** (`/relay-*`) — unique to a particular vault.
- `/relay-doc`, `/relay-impl`, `/relay-snippet`, `/relay-presentation`

Skills are auto-invocable or manual-only. The AI proposes artifacts proactively — you approve before they're written.

---

## Interaction Patterns

**Do-then-report** — Low-stakes entries (commentary, session records).
Act first, mention what was written. No approval needed.

**Propose-then-act** — Substantive artifacts (docs, impls, snippets).
AI identifies the opportunity, proposes, writes only after approval.

The boundary is clear: the AI captures freely, but you own the knowledge base.

---

## The Workflow in Practice

```mermaid
graph LR
    A[Load context] --> B[Anchor to quest]
    B --> C[Draft doc & impl]
    C --> D[Execute]
    D --> E[Reflect]
    E --> A
```

---

## Closing Thoughts

**What's next:**

- **Context domain template** — a starter kit for spinning up new domains, with a Claude skill to initialize the directory structure, templates, and skill scaffolding. Happy to share if there's interest.

- **Numeric design spec repo** — a dedicated repository (or even a context domain itself) for saving and recording design specs at Numeric. If we want the team to share in this workflow, the infrastructure is ready.

<!-- Speaker note: The template is the "create-react-app" for context domains. The Numeric repo is the pitch for team adoption. -->
