#!/usr/bin/env python3

"""Tag audit for the Data Relay vault.

Two-way check:
1. Notes using tags not in tags.md or known as implicit type/workflow tags.
2. Subject tags in tags.md with zero notes using them.
"""

from __future__ import annotations

import re
from pathlib import Path

VAULT_ROOT = Path(__file__).resolve().parent.parent.parent

SCAN_DIRS = [
    VAULT_ROOT / "chassis" / "knowledge" / "inbox",
    VAULT_ROOT / "chassis" / "knowledge" / "codex",
    VAULT_ROOT / "chassis" / "knowledge" / "notes",
    VAULT_ROOT / "chassis" / "knowledge" / "evergreens",
    VAULT_ROOT / "local" / "docs",
    VAULT_ROOT / "local" / "impls",
    VAULT_ROOT / "chassis" / "knowledge" / "maps",
    VAULT_ROOT / "local" / "resources",
    VAULT_ROOT / "chassis" / "tracking" / "missions",
    VAULT_ROOT / "chassis" / "tracking" / "operations",
    VAULT_ROOT / "chassis" / "tracking" / "projects",
    VAULT_ROOT / "chassis" / "tracking" / "quests",
]

SCAN_FILES = [
    VAULT_ROOT / "tools.md",
    VAULT_ROOT / "TODO.md",
    VAULT_ROOT / "commentary.md",
    VAULT_ROOT / "garden.md",
    VAULT_ROOT / "organization.md",
    VAULT_ROOT / "tags.md",
]

# Tags implicit from templates and note types — valid in frontmatter
# but not listed as subject tags in tags.md.
IMPLICIT_TAGS = {
    "codex", "dashboard", "doc", "draft", "evergreen", "garden",
    "ideas", "impl", "inbox", "map", "meta", "note", "registry",
    "resource", "snippet",
}

FRONTMATTER_PATTERN = re.compile(r"^---\n(.*?)\n---", re.DOTALL)
TABLE_TAG_PATTERN = re.compile(r"^\|\s*`([^`]+)`\s*\|", re.MULTILINE)


# --- Parsing ---


def parse_tags_md() -> tuple[set[str], set[str]]:
    """Parse tags.md and return (subject_tags, status_tags)."""
    content = (VAULT_ROOT / "tags.md").read_text()

    # Split on section headers to isolate each table.
    sections = re.split(r"^## ", content, flags=re.MULTILINE)
    subject_tags: set[str] = set()
    status_tags: set[str] = set()

    for section in sections:
        if section.startswith("Subject Tags"):
            subject_tags = set(TABLE_TAG_PATTERN.findall(section))
        elif section.startswith("Status Tags"):
            status_tags = set(TABLE_TAG_PATTERN.findall(section))

    return subject_tags, status_tags


def extract_tags(content: str) -> list[str]:
    """Extract the tags list from YAML frontmatter."""
    match = FRONTMATTER_PATTERN.match(content)
    if not match:
        return []

    tags: list[str] = []
    in_tags = False

    for line in match.group(1).split("\n"):
        if line.startswith("tags:"):
            in_tags = True
            continue
        if in_tags:
            tag_match = re.match(r"^\s+-\s+(\S+)", line)
            if tag_match:
                tags.append(tag_match.group(1))
            else:
                break

    return tags


def collect_all_tags() -> dict[str, list[str]]:
    """Scan all notes and return a mapping of tag -> list of files using it."""
    tag_usage: dict[str, list[str]] = {}

    files: list[Path] = []
    for directory in SCAN_DIRS:
        if not directory.exists():
            continue
        files.extend(sorted(directory.glob("*.md")))
    for flat_file in SCAN_FILES:
        if flat_file.exists():
            files.append(flat_file)

    for filepath in files:
        try:
            content = filepath.read_text()
        except OSError:
            continue
        tags = extract_tags(content)
        rel_path = str(filepath.relative_to(VAULT_ROOT))
        for tag in tags:
            tag_usage.setdefault(tag, []).append(rel_path)

    return tag_usage


# --- Main ---


def main() -> None:
    subject_tags, status_tags = parse_tags_md()
    all_known = subject_tags | status_tags | IMPLICIT_TAGS
    tag_usage = collect_all_tags()

    # 1. Unknown tags — used in notes but not in any known category.
    unknown: dict[str, list[str]] = {}
    for tag, files in sorted(tag_usage.items()):
        if tag not in all_known:
            unknown[tag] = files

    if unknown:
        print("Unknown tags (not in tags.md or implicit):\n")
        for tag, files in sorted(unknown.items()):
            print(f"  {tag}")
            for filepath in files:
                print(f"    - {filepath}")
        print()
    else:
        print("No unknown tags found.\n")

    # 2. Unused subject tags — in tags.md but no notes use them.
    unused = sorted(tag for tag in subject_tags if tag not in tag_usage)

    if unused:
        print(f"Unused subject tags ({len(unused)}):\n")
        for tag in unused:
            print(f"  {tag}")
        print()
    else:
        print("All subject tags are in use.\n")

    # 3. Subject tag usage summary.
    print("Subject tag usage:\n")
    for tag in sorted(subject_tags):
        count = len(tag_usage.get(tag, []))
        print(f"  {tag:<24s}  {count:>3}")


if __name__ == "__main__":
    main()
