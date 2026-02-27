#!/usr/bin/env python3

"""Vault health dashboard for the Data Relay.

Quick overview: note counts by directory, inbox queue depth, commentary
and garden entry counts, recently modified files, and total word count.
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

VAULT_ROOT = Path(__file__).resolve().parent.parent.parent

DIRECTORIES = [
    ("inbox", VAULT_ROOT / "chassis" / "knowledge" / "inbox"),
    ("codex", VAULT_ROOT / "chassis" / "knowledge" / "codex"),
    ("notes", VAULT_ROOT / "chassis" / "knowledge" / "notes"),
    ("evergreens", VAULT_ROOT / "chassis" / "knowledge" / "evergreens"),
    ("docs", VAULT_ROOT / "local" / "docs"),
    ("impls", VAULT_ROOT / "local" / "impls"),
    ("snippets", VAULT_ROOT / "local" / "snippets"),
    ("maps", VAULT_ROOT / "chassis" / "knowledge" / "maps"),
    ("resources", VAULT_ROOT / "local" / "resources"),
    ("missions", VAULT_ROOT / "chassis" / "tracking" / "missions"),
    ("operations", VAULT_ROOT / "chassis" / "tracking" / "operations"),
    ("projects", VAULT_ROOT / "chassis" / "tracking" / "projects"),
    ("quests", VAULT_ROOT / "chassis" / "tracking" / "quests"),
]

FRONTMATTER_PATTERN = re.compile(r"^---\n(.*?)\n---", re.DOTALL)
INBOX_TAG_PATTERN = re.compile(r"^\s+-\s+inbox\s*$", re.MULTILINE)
COMMENTARY_ENTRY_PATTERN = re.compile(r"^- \*\*\d{4}-\d{2}-\d{2}", re.MULTILINE)
GARDEN_ENTRY_PATTERN = re.compile(r"^- \*\*", re.MULTILINE)

RECENT_COUNT = 5


# --- Counters ---


def count_by_directory() -> list[tuple[str, int]]:
    """Count files in each note directory."""
    counts: list[tuple[str, int]] = []
    for name, directory in DIRECTORIES:
        if not directory.exists():
            counts.append((name, 0))
            continue
        file_count = sum(1 for f in directory.iterdir() if f.is_file())
        counts.append((name, file_count))
    return counts


def count_inbox_queue() -> int:
    """Count notes tagged with inbox across all directories."""
    count = 0
    for _, directory in DIRECTORIES:
        if not directory.exists():
            continue
        for md_file in directory.glob("*.md"):
            try:
                content = md_file.read_text()
            except OSError:
                continue
            match = FRONTMATTER_PATTERN.match(content)
            if match and INBOX_TAG_PATTERN.search(match.group(1)):
                count += 1
    return count


def count_commentary_entries() -> int:
    """Count dated entries in commentary.md."""
    filepath = VAULT_ROOT / "commentary.md"
    if not filepath.exists():
        return 0
    content = filepath.read_text()
    return len(COMMENTARY_ENTRY_PATTERN.findall(content))


def count_garden_ideas() -> int:
    """Count bold-prefixed entries in garden.md."""
    filepath = VAULT_ROOT / "garden.md"
    if not filepath.exists():
        return 0
    content = filepath.read_text()
    return len(GARDEN_ENTRY_PATTERN.findall(content))


def find_recent_files() -> list[tuple[str, float]]:
    """Find the most recently modified files across note directories."""
    files: list[tuple[str, float]] = []
    for _, directory in DIRECTORIES:
        if not directory.exists():
            continue
        for filepath in directory.iterdir():
            if not filepath.is_file():
                continue
            rel_path = str(filepath.relative_to(VAULT_ROOT))
            files.append((rel_path, filepath.stat().st_mtime))

    files.sort(key=lambda pair: pair[1], reverse=True)
    return files[:RECENT_COUNT]


def total_word_count() -> int:
    """Count words across all markdown files in note directories (body only)."""
    total = 0
    for _, directory in DIRECTORIES:
        if not directory.exists():
            continue
        for md_file in directory.glob("*.md"):
            try:
                content = md_file.read_text()
            except OSError:
                continue
            # Strip frontmatter before counting.
            match = FRONTMATTER_PATTERN.match(content)
            body = content[match.end() :] if match else content
            total += len(body.split())
    return total


# --- Main ---


def main() -> None:
    counts = count_by_directory()
    total_notes = sum(count for _, count in counts)

    print(f"Vault health — {total_notes} notes\n")

    # Note counts by directory.
    print("Notes by directory:")
    label_width = max(len(name) for name, _ in counts)
    for name, count in counts:
        bar = "#" * count
        print(f"  {name:<{label_width}}  {count:>3}  {bar}")
    print()

    # Inbox queue.
    inbox_depth = count_inbox_queue()
    print(f"Inbox queue:         {inbox_depth} note(s) awaiting review")

    # Commentary and garden.
    commentary_count = count_commentary_entries()
    garden_count = count_garden_ideas()
    print(f"Commentary entries:   {commentary_count}")
    print(f"Garden ideas:         {garden_count}")
    print()

    # Recently modified.
    recent = find_recent_files()
    if recent:
        print("Recently modified:")
        for rel_path, mtime in recent:
            date_str = datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M")
            print(f"  {date_str}  {rel_path}")
        print()

    # Word count.
    words = total_word_count()
    print(f"Total words:  {words:,}")


if __name__ == "__main__":
    main()
