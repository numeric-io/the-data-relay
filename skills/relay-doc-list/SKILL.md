---
name: relay-doc-list
description: List documents saved in the Data Relay docs and impls directories. Use this to see what design docs, specs, architecture docs, and implementation plans have been preserved from past sessions.
allowed-tools: Read, Glob, Bash
---

## Vault Path

Resolve the Data Relay vault path before any file operations:

```bash
jq -r '.["data-relay"].path' ~/.claude/domains.json | sed "s|~|$HOME|"
```

Use the resolved absolute path (`<vault>`) for all Glob and Read calls below. Do NOT pass `~` to Glob or Read — they require absolute paths.

## Instructions

List all documents in `<vault>/local/docs/` and `<vault>/local/impls/`.

For each document found, report:
- Filename
- Type (doc or impl, from frontmatter)
- Description (from frontmatter)
- Project (from frontmatter)
- Created date

Present as a clean list, grouped by type (docs first, then impls), sorted by created date (newest first) within each group. If a directory is empty, say so.
