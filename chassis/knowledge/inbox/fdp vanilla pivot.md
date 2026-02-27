---
type: draft
description: The FDP dashboard's pivot from React to vanilla HTML/JS — a case study in choosing simplicity over abstraction.
tags:
  - inbox
  - code-design
maps:
links:
created_at: 2026-02-08
---

# FDP Vanilla Pivot

The FDP (Financial Data Platform) subsystem framework includes a developer dashboard — a UI for monitoring subsystem health, viewing seeding status, and managing teardowns. The dashboard went through a React implementation before being reverted entirely to vanilla HTML/JS. The decision and its reasoning are a concrete case study of the "abstractions are never zero cost" principle.

## What happened

1. **Initial implementation used React.** Claude built a full React UI pilot for the dashboard, pulling in `@numeric-io/ui` components (Badge, Card, etc.) and the standard Numeric theme system.

2. **Immediate rejection.** The React implementation was over-engineered for what the dashboard actually needed. The dashboard is a dev tool — a single page showing status grids, tables, and key-value pairs. It doesn't need component lifecycle, state management, or a build step.

3. **Full revert to vanilla.** The dashboard was reimplemented as a single HTML file (`dashboard-shell.html`) served directly by the backend. No React, no build step, no `@numeric-io/ui`. The backend injects CSS variables (`--fdp-*`) by replacing a `/* THEME_VARS */` placeholder at serve time.

## Why vanilla was the right call

- **The UI is simple.** Section renderers (stat-grid, table, status-list, kv, html, group-header, banner) cover every UI pattern the dashboard needs. No component composition, no routing, no client-side state.

- **No build step.** The HTML file is served as-is. No bundler, no transpilation, no node_modules. One file, zero dependencies. This is a dev tool that should Just Work.

- **The abstraction budget was wrong.** React + a component library is the right choice for Numeric's customer-facing UI. It's the wrong choice for a developer dashboard that will stay small, change rarely, and is maintained by the data platform team, not frontend engineers.

- **Theming still works.** CSS variables injected at serve time give the dashboard visual consistency with the rest of the platform without coupling it to the React theme system.

## The broader principle

From [[tigerstyle|TigerStyle]]: "Use only a minimum of excellent abstractions but only if they make the best sense of the domain. Abstractions are never zero cost."

The cost of React here was:
- A build step for a single-page dev tool
- A dependency on `@numeric-io/ui` and its transitive dependencies
- Cognitive overhead for future maintainers who'd need to understand the React component tree for what amounts to a status page

The cost of vanilla was:
- String-based HTML generation (less type-safe)
- No component reuse across other UIs

For a dev tool dashboard, the vanilla costs are acceptable. The React costs are not. The decision framework: **match the abstraction to the domain, not the team's default stack.**

## Aftermath

The vanilla dashboard shipped and has been stable. The section renderer pattern (each renderer is a pure function from data → HTML string) turned out to be simpler to extend than the React component approach would have been. New section types are added by writing a function, not by creating a component with props, types, and styles.
