---
name: relay-record
description: Record a session summary in the Data Relay's daily session log. Creates or appends to today's daily session note with a structured summary of what was worked on. Use this at session end or at natural completion points to capture what happened before context is lost.
allowed-tools: Read, Write, Edit, Glob, Grep, Bash
---

## Vault Path

Resolve the Data Relay vault path before any file operations:

```bash
jq -r '.["data-relay"].path' ~/.claude/domains.json | sed "s|~|$HOME|"
```

Use the resolved absolute path (`<vault>`) for all file operations below. Do NOT pass `~` to Glob, Read, or Write — they require absolute paths.

## Instructions

Record a session summary in today's daily session note at `<vault>/periodics/dailies/`.

The topic: $ARGUMENTS

### Determine today's file

Get today's date via `date +%Y-%m-%d`. The target file is `<vault>/periodics/dailies/<YYYY-MM-DD>.md`.

### If today's file does not exist

1. Read the template at `<vault>/meta/templates/daily-session.md`.
2. Create the file, replacing `{{date:YYYY-MM-DD}}` with today's date (and `{{date}}` with today's date).
3. Then append the session summary section (see format below).

### If today's file already exists

1. Read the existing file.
2. Append the session summary section at the end of the file.

### Session summary format

Append the following structure:

```markdown

## Session: <descriptive title>

<structured session summary>
```

The **title** should concisely describe what the session covered (e.g., "Vault restructuring and flat file migration", "ClickHouse schema design for CDC pipeline", "Debugging inngest function timeouts").

The **summary** should cover:

- **What was worked on and why** — the goals and motivation for the session.
- **Key decisions made** — architectural choices, design tradeoffs, approach selection.
- **Files created or modified** — with paths, so the summary serves as a changelog.
- **Problems encountered and how they were solved** — debugging insights, workarounds, root causes found.
- **What's pending or next** — loose threads, follow-up tasks, things left unfinished.

Write the summary in the same structured, detailed style as Claude Code's conversation summaries. Use bullet points, code spans for file paths and function names, and wikilinks to related vault notes where applicable.

### After writing

This is a **do-then-report** skill. Write the session record directly, then mention what was added to March in a sentence or two. No approval needed — the value is in capturing the summary before context is lost.

## Quality bar

- **Be specific.** File paths, function names, error messages — the summary should be useful when revisiting weeks later.
- **Use `[[wikilinks]]`** to connect to related notes in the vault — projects, quests, codex entries.
- **Use backtick code spans** for file paths, function names, and CLI commands.
- **Don't pad.** If the session was short, the summary should be short. Match the depth of the summary to the substance of the session.
