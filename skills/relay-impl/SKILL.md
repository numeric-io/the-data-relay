---
name: relay-impl
description: Save a generated implementation plan to the Data Relay. Use this when a conversation produces a concrete, code-level plan that bridges a spec to working code — file paths, function signatures, types, wiring, and design decisions. Propose saving to March first; invoke only after approval.
allowed-tools: Read, Write, Edit, Glob, Grep, Bash
---

## Vault Path

Resolve the Data Relay vault path before any file operations:

```bash
jq -r '.["data-relay"].path' ~/.claude/domains.json | sed "s|~|$HOME|"
```

Use the resolved absolute path (`<vault>`) for all file operations below. Do NOT pass `~` to Glob, Read, or Write — they require absolute paths.

## Instructions

Save an implementation plan to `<vault>/local/impls/`.

The topic: $ARGUMENTS

1. Read `<vault>/tags.md` to check available subject tags.
2. Read `<vault>/meta/templates/impl.md` for the template structure.
3. Draft the implementation plan based on the current conversation — the concrete, code-level plan that was generated.
4. **Present the full document to March and ask for explicit approval before writing.** Do not write the file until March confirms. This is mandatory — no exceptions.
5. Once approved, write the file using the template frontmatter:

```yaml
---
type: impl
description: <one-line summary>
tags:
  - inbox
  - <subject tags from the approved list>
spec: <wikilink to the design doc/spec this implements, if one exists>
project: <project wikilink>
created_at: <YYYY-MM-DD>
---
```

6. Use a lowercase, hyphenated filename derived from the plan title (e.g., `lineage-store-read-client.md`, `cdc-backfill-pipeline.md`).

## What belongs in an impl

Implementation plans are the output of "here's a spec (or a goal), generate a plan to build it." They're concrete and code-level:

- **Exact file paths** — where code will be created or modified.
- **Function/method signatures** — names, parameters, return types.
- **Type definitions** — interfaces, schemas, database types.
- **Wiring** — how new code integrates with existing systems (imports, registrations, dependency injection).
- **Design decisions** — rationale for non-obvious choices at the implementation level.
- **Files changed table** — summary of all touched files with change type.

If a plan stays at the level of "we should add a caching layer" without specifying files, types, and method signatures, it's a doc, not an impl.

## Quality bar

- **Be concrete.** File paths, method names, type shapes. Vague plans don't qualify.
- **Cite the spec.** If there's a design doc or spec that this plan implements, link it via the `spec:` frontmatter field.
- **Use `[[wikilinks]]`** to connect to related notes in the vault.
- **Use Mermaid diagrams** in the Architecture Notes section when relationships between deliverables are easier to see than read.
- **Cross-link to tracking notes** where relevant (e.g., `[[Project Omega - FDP subsystems framework|Project Omega]]`).
- The plan should be self-contained enough that someone could pick it up and implement it without the original conversation.
- To introduce a new subject tag not in `tags.md`, ask March for approval first.
