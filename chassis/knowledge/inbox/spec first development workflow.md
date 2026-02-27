---
type: draft
description: March's signature development methodology — iteratively refine specs and planning docs until they're implementation-ready, then execute.
tags:
  - inbox
  - code-design
maps:
links:
created_at: 2026-02-08
---

# Spec-First Development Workflow

A pattern that emerged across dozens of sessions building the Numeric data platform: invest heavily in articulating requirements and design upfront, iterate on the design artifacts themselves, and only move to implementation when the spec is solid.

## The pattern

```mermaid
flowchart LR
    A[Rough idea] --> B[Draft spec / planning doc]
    B --> C[Review cycle]
    C --> D{Spec solid?}
    D -->|No| B
    D -->|Yes| E[Implement from spec]
    E --> F[Test against spec]
```

1. **Start with a document, not code.** Write a spec, planning doc, or schema design that captures the full scope of what needs to be built. This is a first-class output — not an afterthought.

2. **Iterate on the document.** Run the spec through multiple revision cycles. Rename things, restructure sections, pressure-test edge cases. The FDP subsystem framework proposal went through at least four naming cycles (FDPSubsystem → FDPComponentManifest → FDPSystemManifest → back to FDPSubsystem). This is cheaper than renaming in code.

3. **Implement from the spec.** Once the document is stable, use it as the implementation blueprint. Multi-file changes — schema through API to tests — flow directly from the spec. The VCoA CRUD API is a strong example: Drizzle ORM schema, ClickHouse materialized views, API endpoints, and integration tests all derived from a single spec document that went through many rounds of refinement.

4. **Test against the spec.** The spec defines the acceptance criteria. Tests validate that the implementation matches what was designed, not just that it "works."

## Why this works

- **Revision is cheap in documents, expensive in code.** Restructuring a markdown spec takes seconds. Restructuring a multi-file TypeScript implementation takes hours. Doing the thinking upfront in prose forces you to resolve ambiguity before it's embedded in code.

- **The spec becomes documentation.** After implementation, the spec document is already a comprehensive reference for what was built and why. No separate documentation pass needed.

- **It constrains Claude's scope.** When working with Claude Code, a clear spec prevents the over-engineering and scope creep that happens when requirements are vague. "Implement section 3 of the spec" is a much tighter instruction than "build a CRUD API for VCoA."

## Where it's been applied

- **VCoA CRUD API** (~7 sessions) — Schema design, ClickHouse views, endpoint planning, integration tests. All driven from an iteratively refined spec.
- **FDP subsystem framework** (~4 sessions) — Technical proposal refined through multiple naming and structural cycles before any code was written.
- **ClickHouse materialized views** — Spec for line assignment views iterated until the query patterns were right, then implemented.
- **Burndown execution plans** — Detailed step-by-step execution specs written before multi-step implementation.

## Anti-patterns to avoid

- **Implementing before the spec is stable.** Several sessions went sideways when implementation started before the plan was reviewed. The rule: present the plan, wait for approval, then execute.
- **Incremental edits to docs after structural changes.** After renaming or restructuring, rewrite the full file rather than patching. Incremental edits to specs become messy and require repeated corrections.
