---
name: relay-doc
description: Save an implementation document (plan, spec, architecture doc) to the Data Relay docs directory. Use this when a conversation produces a document worth preserving for future reference. Always ask March for confirmation before saving.
allowed-tools: Read, Write, Edit, Glob, Grep, Bash
---

## Vault Path

Resolve the Data Relay vault path before any file operations:

```bash
jq -r '.["data-relay"].path' ~/.claude/domains.json | sed "s|~|$HOME|"
```

Use the resolved absolute path (`<vault>`) for all file operations below. Do NOT pass `~` to Glob, Read, or Write — they require absolute paths.

## Instructions

Save an implementation document to `<vault>/local/docs/`.

The topic: $ARGUMENTS

1. Draft the document content based on the current conversation — the plan, spec, or architecture doc that was worked on together.
2. **Present the full document to March and ask for explicit approval before writing.** Do not write the file until March confirms. This is mandatory — no exceptions.
3. Once approved, write the file using the `meta/templates/doc.md` template:

```yaml
---
type: doc
description: <one-line summary>
tags:
  - inbox
project: <project or codebase name>
created_at: <YYYY-MM-DD>
---
```

4. Use a lowercase, hyphenated filename derived from the document title (e.g., `cdc-pipeline-migration-plan.md`).

## Quality bar

- **Cite sources** wherever possible — link to documentation, related code, or prior art.
- **Use `[[wikilinks]]`** to connect to related notes in the vault.
- **Use Mermaid diagrams** where flows or architecture are easier to see than read.
- The document should be self-contained enough that revisiting it weeks later provides useful context.
