---
name: relay-doc-search
description: Search the Data Relay docs and impls directories for documents relevant to the current work. Use this when a past design doc, spec, architecture doc, or implementation plan might inform the current task.
allowed-tools: Read, Glob, Grep, Bash
---

## Vault Path

Resolve the Data Relay vault path before any file operations:

```bash
jq -r '.["data-relay"].path' ~/.claude/domains.json | sed "s|~|$HOME|"
```

Use the resolved absolute path (`<vault>`) for all file operations below. Do NOT pass `~` to Glob, Read, or Grep — they require absolute paths.

## Instructions

Search `<vault>/local/docs/` and `<vault>/local/impls/` for documents related to: $ARGUMENTS

Search strategy:
1. Grep file contents in both directories for keywords related to the query.
2. Read frontmatter of matches to check project, type, and description relevance.
3. For strong matches, read and summarize the relevant sections.

Return a summary of what you found, with filenames, types (doc vs impl), and the key points that are relevant to the current work. If nothing matches, say so — that's useful information too.
