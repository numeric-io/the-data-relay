---
type: snippet
---

# Snippet Format

Snippets are code files in the target language, not Markdown. Metadata and commentary appear as line comments.

## Comment syntax

Use the standard line comment prefix for the language:

- `//` — rust, typescript, javascript, go, zig, swift, c, c++, java, kotlin
- `#` — python, ruby, shell, elixir
- `--` — sql, lua, haskell, elm
- `(* ... *)` — ocaml

## File extension

Use the standard extension for the language (`.rs`, `.ts`, `.py`, `.sql`, `.lua`, `.gleam`, `.ml`, `.go`, `.zig`, etc.).

## Structure

The file has three sections — header, code, and notes — separated by blank lines:

    <C> <Title>
    <C>
    <C> <One-line description.>
    <C>
    <C> source: <origin — project name, URL, or "original">
    <C> created: <YYYY-MM-DD>
    <C> tags: <comma-separated subject tags>
    <C>
    <C> <Explanation prose. What the snippet does, why it's interesting.
    <C> Wrap at ~80 characters. Use [[wikilink]] syntax for vault cross-references
    <C> even in comments — Obsidian won't resolve them, but they're readable
    <C> pointers.>
    <C>
    <C> References:
    <C> - <URL or [[wikilink]]>

    <code>

    <C> Notes:
    <C> - <usage notes, tradeoffs, variations>

`<C>` is the comment prefix for the target language.

The header block, code, and notes block are each separated by a blank line. The References and Notes sections are optional — include them when there's something worth citing or calling out.
