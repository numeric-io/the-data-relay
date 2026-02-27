---
type: draft
description: Lessons from 30 sessions on how to get the most out of Claude Code — front-load constraints, catch wrong approaches early, and keep scope tight.
tags:
  - inbox
  - meta
maps:
links:
created_at: 2026-02-08
---

# Working Effectively with Claude Code

Distilled from 30 sessions and 359 messages across 5 weeks of data platform work. These are patterns that consistently made sessions productive, and anti-patterns that consistently wasted time.

## What works

### Front-load constraints

The single biggest predictor of session quality is how much context the first message provides. Specific constraints dramatically reduce wrong-approach corrections.

**Good:** "Add ClickHouse Cloud egress IPs to the warehouse01 RDS security group only. Do not modify the shared VPC module."

**Bad:** "Add the ClickHouse IPs to the security group." (Claude modified the shared VPC module, which would have affected all instances.)

**Good:** "Build this as vanilla HTML/JS. No React, no build step, keep it simple."

**Bad:** "Build a dashboard UI." (Claude built a full React implementation that was immediately reverted.)

The pattern: say what you want AND what you don't want. Specify the scope boundary explicitly.

### Demand a plan before code

Claude will start implementing if you don't stop it. For any non-trivial task, require a plan first:

- "Review this and propose a plan. Do NOT start implementing."
- "Present the approach first. Wait for my approval before writing code."

This is now codified in CLAUDE.md as a standing instruction. It prevents the most common friction pattern: Claude builds the wrong thing, you catch it 50 lines in, and the session derails into cleanup.

### Spec-driven sessions

The most productive sessions used a [[spec first development workflow|spec-first workflow]]:

1. Write/refine a spec or planning document.
2. Review the spec together.
3. Implement from the spec, one section at a time.

This keeps Claude's scope tight and gives you a document to point at when it drifts.

### Course-correct early

When Claude takes a wrong approach, interrupt immediately. Don't let it finish building the wrong thing. A quick "Stop — wrong approach. Here's what I actually want..." saves 10 minutes of cleanup. This isn't rude, it's efficient.

## What doesn't work

### Vague initial prompts

"Add emoji support to the lakehouse client" — Claude spent an entire session exploring the codebase without producing any actionable code. A better prompt would specify which function, which file, and what "emoji support" means concretely.

### Letting Claude explore indefinitely

Claude will read file after file if you let it. For exploration tasks, set explicit boundaries: "Read these 3 files, then propose a plan." Or: "You have 5 file reads to understand the relevant code, then tell me your approach."

### Assuming Claude will follow existing patterns

Claude doesn't always check how similar things are done elsewhere in the codebase. When there's an established pattern (e.g., "use Infisical CLI as shown in start_prod.sh"), reference it explicitly in the prompt.

### Incremental doc edits after structural changes

After renaming variables, restructuring sections, or changing terminology in a spec, ask for a full rewrite rather than incremental edits. Find-and-replace across a document with many cross-references invariably leaves stale references.

## The meta-lesson

Claude Code is a capable but occasionally misguided collaborator. It needs steering, not autonomy. The friction profile across 30 sessions: 16 wrong-approach corrections, 10 misunderstood requests, 5 excessive-scope issues. The common thread: insufficient constraints in the initial prompt. The fix is almost always more specificity upfront, not more corrections after the fact.
