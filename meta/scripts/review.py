#!/usr/bin/env python3
# 
"""Interactive review script for Data Relay inbox queue.

Finds all notes tagged with #inbox, presents each in Helix for editing,
then prompts for disposition: approve, move, promote, skip, or delete.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

VAULT_ROOT = Path(__file__).resolve().parent.parent.parent
INBOX_DIR = VAULT_ROOT / "chassis" / "knowledge" / "inbox"
CODEX_DIR = VAULT_ROOT / "chassis" / "knowledge" / "codex"
DOCS_DIR = VAULT_ROOT / "local" / "docs"
NOTES_DIR = VAULT_ROOT / "chassis" / "knowledge" / "notes"
EVERGREENS_DIR = VAULT_ROOT / "chassis" / "knowledge" / "evergreens"

SEARCH_DIRS = [INBOX_DIR, CODEX_DIR, DOCS_DIR, NOTES_DIR, EVERGREENS_DIR]

FRONTMATTER_PATTERN = re.compile(r"^---\n(.*?)\n---", re.DOTALL)
INBOX_TAG_PATTERN = re.compile(r"^\s+-\s+inbox\s*$", re.MULTILINE)
TYPE_PATTERN = re.compile(r"^(type:\s+)\S+", re.MULTILINE)


# --- Frontmatter helpers ---


def has_inbox_tag(content: str) -> bool:
    """Check if content has '- inbox' in the tags frontmatter."""
    match = FRONTMATTER_PATTERN.match(content)
    if not match:
        return False
    return bool(INBOX_TAG_PATTERN.search(match.group(1)))


def remove_inbox_tag(content: str) -> str:
    """Remove the '  - inbox' line from frontmatter tags only."""
    match = FRONTMATTER_PATTERN.match(content)
    if not match:
        return content
    frontmatter_start = match.start(1)
    frontmatter_end = match.end(1)
    frontmatter = content[frontmatter_start:frontmatter_end]
    cleaned = INBOX_TAG_PATTERN.sub("", frontmatter)
    # Remove any blank lines left behind by the substitution.
    cleaned = re.sub(r"\n{2,}", "\n", cleaned)
    return content[:frontmatter_start] + cleaned + content[frontmatter_end:]


def update_type(content: str, new_type: str) -> str:
    """Update the type field in frontmatter."""
    return TYPE_PATTERN.sub(rf"\g<1>{new_type}", content, count=1)


def add_tag(content: str, tag: str) -> str:
    """Add a tag to the frontmatter tags list if not already present."""
    tag_line = f"  - {tag}"
    if re.search(rf"^\s+-\s+{re.escape(tag)}\s*$", content, re.MULTILINE):
        return content
    # Insert after the last existing tag line within frontmatter.
    lines = content.split("\n")
    last_tag_index = None
    in_frontmatter = False
    in_tags = False
    for i, line in enumerate(lines):
        if line.strip() == "---":
            if in_frontmatter:
                break  # End of frontmatter.
            in_frontmatter = True
            continue
        if in_frontmatter and line.startswith("tags:"):
            in_tags = True
            continue
        if in_tags:
            if re.match(r"^\s+-\s+", line):
                last_tag_index = i
            else:
                break
    if last_tag_index is not None:
        lines.insert(last_tag_index + 1, tag_line)
    return "\n".join(lines)


# --- File helpers ---


def get_location(filepath: Path) -> str:
    """Get the vault-relative location category of a note."""
    try:
        rel = filepath.relative_to(VAULT_ROOT)
    except ValueError:
        return "other"
    first_dir = rel.parts[0] if len(rel.parts) > 1 else ""
    if first_dir == "inbox":
        return "inbox"
    if first_dir == "codex":
        return "codex"
    if first_dir == "docs":
        return "docs"
    return "other"


def find_inbox_notes() -> list[Path]:
    """Find all notes tagged with 'inbox', sorted by mtime ascending."""
    tagged: list[Path] = []
    for search_dir in SEARCH_DIRS:
        if not search_dir.exists():
            continue
        for md_file in search_dir.glob("*.md"):
            try:
                content = md_file.read_text()
            except OSError:
                continue
            if has_inbox_tag(content):
                tagged.append(md_file)
    tagged.sort(key=lambda p: p.stat().st_mtime)
    return tagged


def move_note(source: Path, dest_dir: Path, content: str) -> Path:
    """Write content to dest_dir / source.name and remove source."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / source.name
    # Handle name collisions.
    counter = 1
    while dest.exists():
        stem = source.stem
        suffix = source.suffix
        dest = dest_dir / f"{stem} ({counter}){suffix}"
        counter += 1
    dest.write_text(content)
    source.unlink()
    return dest


# --- Interactive helpers ---


def prompt_choice(options: list[tuple[str, str]]) -> str:
    """Present numbered options and return the chosen key."""
    for i, (_key, label) in enumerate(options, 1):
        print(f"  {i}. {label}")
    while True:
        try:
            raw = input("\n  Choice: ").strip()
            if not raw:
                continue
            index = int(raw) - 1
            if 0 <= index < len(options):
                return options[index][0]
        except ValueError:
            pass
        except (EOFError, KeyboardInterrupt):
            print()
            sys.exit(0)
        print(f"  Please enter 1-{len(options)}.")


def confirm(prompt: str) -> bool:
    """Ask for yes/no confirmation."""
    while True:
        try:
            response = input(f"  {prompt} [y/n]: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return False
        if response in ("y", "yes"):
            return True
        if response in ("n", "no"):
            return False


# --- Review logic ---


def review_inbox_note(filepath: Path, content: str, tag_removed: bool) -> str:
    """Handle review actions for an inbox/ note."""
    if tag_removed:
        print("  inbox tag removed. Where should this note go?")
        action = prompt_choice([
            ("notes", "Move to notes/"),
            ("codex", "Move to codex/"),
            ("evergreen", "Promote to evergreens/"),
            ("keep", "Keep in inbox/"),
        ])
    else:
        action = prompt_choice([
            ("approve", "Approve (move to notes/)"),
            ("codex", "Move to codex/"),
            ("evergreen", "Promote to evergreens/"),
            ("do_nothing", "Do nothing"),
            ("delete", "Delete"),
        ])

    if action in ("approve", "notes"):
        if not tag_removed:
            content = remove_inbox_tag(content)
        content = update_type(content, "note")
        dest = move_note(filepath, NOTES_DIR, content)
        print(f"  -> Moved to {dest.relative_to(VAULT_ROOT)}")
        return "approved"

    if action == "codex":
        if not tag_removed:
            content = remove_inbox_tag(content)
        content = update_type(content, "codex")
        content = add_tag(content, "codex")
        dest = move_note(filepath, CODEX_DIR, content)
        print(f"  -> Moved to {dest.relative_to(VAULT_ROOT)}")
        return "moved"

    if action == "evergreen":
        if not tag_removed:
            content = remove_inbox_tag(content)
        content = update_type(content, "evergreen")
        dest = move_note(filepath, EVERGREENS_DIR, content)
        print(f"  -> Promoted to {dest.relative_to(VAULT_ROOT)}")
        return "promoted"

    if action == "keep":
        print("  -> Kept in inbox/")
        return "skipped"

    if action == "delete":
        if confirm("Are you sure?"):
            filepath.unlink()
            print("  -> Deleted.")
            return "deleted"
        return "skipped"

    # "do_nothing"
    return "skipped"


def review_codex_note(filepath: Path, content: str, tag_removed: bool) -> str:
    """Handle review actions for a codex/ note."""
    if tag_removed:
        print("  inbox tag already removed. Anything else?")
        action = prompt_choice([
            ("done", "Done"),
            ("evergreen", "Promote to evergreens/"),
        ])
        if action == "evergreen":
            content = update_type(content, "evergreen")
            dest = move_note(filepath, EVERGREENS_DIR, content)
            print(f"  -> Promoted to {dest.relative_to(VAULT_ROOT)}")
            return "promoted"
        return "approved"

    action = prompt_choice([
        ("approve", "Approve (remove inbox tag)"),
        ("evergreen", "Promote to evergreens/"),
        ("do_nothing", "Do nothing"),
        ("delete", "Delete"),
    ])

    if action == "approve":
        content = remove_inbox_tag(content)
        filepath.write_text(content)
        print("  -> inbox tag removed.")
        return "approved"

    if action == "evergreen":
        if not tag_removed:
            content = remove_inbox_tag(content)
        content = update_type(content, "evergreen")
        dest = move_note(filepath, EVERGREENS_DIR, content)
        print(f"  -> Promoted to {dest.relative_to(VAULT_ROOT)}")
        return "promoted"

    if action == "delete":
        if confirm("Are you sure?"):
            filepath.unlink()
            print("  -> Deleted.")
            return "deleted"
        return "skipped"

    return "skipped"


def review_doc_note(filepath: Path, content: str, tag_removed: bool) -> str:
    """Handle review actions for a docs/ note. Docs stay in place — just remove the inbox tag."""
    if tag_removed:
        print("  inbox tag already removed.")
        return "approved"

    action = prompt_choice([
        ("approve", "Approve (remove inbox tag)"),
        ("do_nothing", "Do nothing"),
        ("delete", "Delete"),
    ])

    if action == "approve":
        content = remove_inbox_tag(content)
        filepath.write_text(content)
        print("  -> inbox tag removed.")
        return "approved"

    if action == "delete":
        if confirm("Are you sure?"):
            filepath.unlink()
            print("  -> Deleted.")
            return "deleted"
        return "skipped"

    return "skipped"


def review_note(filepath: Path) -> str:
    """Prompt to open a note in Helix, then prompt for disposition. Returns action taken."""
    action = prompt_choice([
        ("review", "Open in Helix"),
        ("skip", "Skip"),
    ])
    if action == "skip":
        return "skipped"

    subprocess.run(["hx", str(filepath)])

    # Re-read after editing.
    if not filepath.exists():
        print("  File was deleted during editing.")
        return "deleted"

    content = filepath.read_text()
    tag_removed = not has_inbox_tag(content)
    location = get_location(filepath)

    if location == "inbox":
        return review_inbox_note(filepath, content, tag_removed)
    if location == "codex":
        return review_codex_note(filepath, content, tag_removed)
    if location == "docs":
        return review_doc_note(filepath, content, tag_removed)

    # Fallback for notes in unexpected locations.
    if tag_removed:
        print("  inbox tag already removed.")
        return "approved"
    action = prompt_choice([
        ("approve", "Approve (remove inbox tag)"),
        ("do_nothing", "Do nothing"),
    ])
    if action == "approve":
        content = remove_inbox_tag(content)
        filepath.write_text(content)
        print("  -> inbox tag removed.")
        return "approved"
    return "skipped"


# --- Main ---


def dry_run() -> None:
    """List notes in the review queue without opening any for editing."""
    notes = find_inbox_notes()

    if not notes:
        print("No notes in the review queue.")
        return

    print(f"{len(notes)} note(s) in the review queue:\n")
    for i, note in enumerate(notes, 1):
        rel_path = note.relative_to(VAULT_ROOT)
        print(f"  {i}. {rel_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Review Data Relay inbox queue.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List notes in the queue without opening for review.",
    )
    args = parser.parse_args()

    if args.dry_run:
        dry_run()
        return

    notes = find_inbox_notes()

    if not notes:
        print("No notes in the review queue.")
        return

    count = len(notes)
    print(f"Found {count} note(s) to review.\n")

    results: dict[str, int] = {
        "approved": 0,
        "moved": 0,
        "promoted": 0,
        "skipped": 0,
        "deleted": 0,
    }

    for i, note in enumerate(notes, 1):
        rel_path = note.relative_to(VAULT_ROOT)
        print(f"[{i}/{count}] {rel_path}")
        action = review_note(note)
        results[action] += 1
        print()

    # Summary.
    print("--- Review complete ---")
    parts = []
    if results["approved"]:
        parts.append(f"{results['approved']} approved")
    if results["moved"]:
        parts.append(f"{results['moved']} moved")
    if results["promoted"]:
        parts.append(f"{results['promoted']} promoted")
    if results["skipped"]:
        parts.append(f"{results['skipped']} skipped")
    if results["deleted"]:
        parts.append(f"{results['deleted']} deleted")
    print(", ".join(parts) if parts else "Nothing to report.")


if __name__ == "__main__":
    main()
