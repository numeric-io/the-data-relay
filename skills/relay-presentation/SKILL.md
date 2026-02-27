---
name: relay-presentation
description: Create a new presentation or work on an existing one in the Data Relay. Use this when preparing slide decks for demos — internal team presentations or external audience demos. Propose the presentation to March first; invoke only after approval.
allowed-tools: Read, Write, Edit, Glob, Grep, Bash
---

## Vault Path

Resolve the Data Relay vault path before any file operations:

```bash
jq -r '.["data-relay"].path' ~/.claude/domains.json | sed "s|~|$HOME|"
```

Use the resolved absolute path (`<vault>`) for all file operations below. Do NOT pass `~` to Glob, Read, or Write — they require absolute paths.

## Instructions

Create a new presentation or continue working on an existing one in `<vault>/local/presentations/`.

The topic: $ARGUMENTS

### Creating a new presentation

1. Read `<vault>/tags.md` to check available subject tags.
2. Read `<vault>/meta/templates/presentation.md` for the template structure.
3. Draft the presentation content based on the current conversation — the topic, audience, and key points to cover.
4. **Present the draft to March and ask for explicit approval before writing.** Do not write the file until March confirms. This is mandatory — no exceptions.
5. Once approved, write the file using the template frontmatter:

```yaml
---
type: presentation
description: <one-line summary>
tags:
  - inbox
  - <subject tags from the approved list>
audience: <internal | external | specific group name>
project: <project wikilink, if applicable>
created_at: <YYYY-MM-DD>
presented_at:
---
```

6. **Naming convention:** `X 101 - Descriptive Title.md` where X is a clever nickname for the topic and the descriptive title is direct and informative. Examples: `Lakehouse 101 - CDC Pipeline Architecture.md`, `Nexl 101 - Expression Language Deep Dive.md`.

### Working on an existing presentation

1. List existing presentations: `Glob` for `<vault>/local/presentations/*.md`.
2. If $ARGUMENTS references an existing presentation, read it.
3. Discuss changes with March — new slides, reordering, refining content, adjusting for a different audience.
4. **Present proposed changes to March and ask for approval before editing.** Same propose-then-act rule applies.
5. Apply approved changes via Edit.

## Slide format

Presentations use `---` (horizontal rule) as slide separators, compatible with Obsidian's built-in Slides core plugin. Each slide is regular Markdown between separators.

Guidelines for slide content:

- **One idea per slide.** Don't cram multiple concepts into a single slide.
- **Use headers for slide titles.** `##` for main slide titles, `###` for sub-sections within a slide.
- **Use Mermaid diagrams** for architecture, flows, and system relationships — they render in Obsidian Slides.
- **Use code blocks** for code examples — keep them short and focused (10-15 lines max per slide).
- **Use bullet points sparingly.** Prefer visuals, diagrams, and short statements over bullet walls.
- **Speaker notes** can go in HTML comments (`<!-- ... -->`) below each slide's content.

## Quality bar

- **Know the audience.** Internal demos can assume shared context; external presentations need more setup and motivation.
- **Tell a story.** Presentations should have a narrative arc — problem, approach, solution, results/demo.
- **Use `[[wikilinks]]`** to connect to related notes in the vault. These won't render in slides but are valuable for Obsidian navigation.
- **Cross-link to tracking notes** where relevant (e.g., `[[Project Omega - FDP subsystems framework|Project Omega]]`).
- **Cite sources** for claims, benchmarks, or external references.
- To introduce a new subject tag not in `tags.md`, ask March for approval first.
