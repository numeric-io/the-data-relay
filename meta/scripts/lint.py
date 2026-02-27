#!/usr/bin/env python3

"""Frontmatter linter for Data Relay notes.

Validates that every note has the required frontmatter fields for its type,
as defined by the templates. Reports errors (missing required fields, malformed
frontmatter) and warnings (empty descriptions).
"""

from __future__ import annotations

import re
import sys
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

FRONTMATTER_PATTERN = re.compile(r"^---\n(.*?)\n---", re.DOTALL)
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# Required fields by note type, derived from templates.
# Types not listed here use FLAT_FILE_REQUIRED as the fallback.
REQUIRED_FIELDS: dict[str, list[str]] = {
    "draft": ["type", "description", "tags", "created_at"],
    "codex": ["type", "description", "tags", "sources", "created_at"],
    "doc": ["type", "description", "tags", "project", "created_at"],
    "impl": ["type", "description", "tags", "spec", "project", "created_at"],
    "evergreen": ["type", "description", "tags", "created_at"],
    "note": ["type", "description", "tags", "created_at"],
    "dashboard": ["type", "description", "tags", "created_at"],
    "map": ["type", "description", "tags", "created_at"],
}

FLAT_FILE_REQUIRED = ["type", "description"]


# --- Frontmatter parsing ---


def parse_frontmatter(content: str) -> dict[str, str | list[str] | None] | None:
    """Parse YAML frontmatter into a dict.

    Returns None if no frontmatter block is found.
    Field values: str (scalar present), list[str] (list items), None (key present, value empty).
    """
    match = FRONTMATTER_PATTERN.match(content)
    if not match:
        return None

    fields: dict[str, str | list[str] | None] = {}
    current_key: str | None = None

    for line in match.group(1).split("\n"):
        # List item.
        list_match = re.match(r"^\s+-\s+(.*)", line)
        if list_match and current_key is not None:
            existing = fields.get(current_key)
            if not isinstance(existing, list):
                fields[current_key] = []
            fields[current_key].append(list_match.group(1).strip())
            continue

        # Key-value pair.
        kv_match = re.match(r"^([\w][\w_]*):\s*(.*)", line)
        if kv_match:
            current_key = kv_match.group(1)
            value = kv_match.group(2).strip()
            fields[current_key] = value if value else None
            continue

    return fields


# --- Linting ---


def lint_file(filepath: Path, is_flat_file: bool) -> tuple[list[str], list[str]]:
    """Lint a single file. Returns (errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []

    try:
        content = filepath.read_text()
    except OSError as exc:
        errors.append(f"Could not read file: {exc}")
        return errors, warnings

    fields = parse_frontmatter(content)
    if fields is None:
        errors.append("No frontmatter found.")
        return errors, warnings

    # Must have a type field.
    note_type = fields.get("type")
    if note_type is None:
        errors.append("Missing required field: type")
        return errors, warnings
    if not isinstance(note_type, str) or not note_type:
        errors.append("Field 'type' is empty.")
        return errors, warnings

    # Determine required fields for this type.
    if is_flat_file:
        required = FLAT_FILE_REQUIRED
    else:
        required = REQUIRED_FIELDS.get(note_type, FLAT_FILE_REQUIRED)

    for field in required:
        if field == "type":
            continue  # Already checked above.
        if field not in fields:
            errors.append(f"Missing required field: {field}")

    # Tags should be a list, not a scalar.
    tags = fields.get("tags")
    if tags is not None and isinstance(tags, str):
        errors.append("Field 'tags' should be a list, not a scalar value.")

    # created_at format check.
    created_at = fields.get("created_at")
    if isinstance(created_at, str) and not DATE_PATTERN.match(created_at):
        errors.append(
            f"Field 'created_at' has invalid format: '{created_at}' (expected YYYY-MM-DD)"
        )

    # Warn on empty description.
    if "description" in fields and fields["description"] is None:
        warnings.append("Field 'description' is empty.")

    return errors, warnings


# --- Main ---


def collect_files() -> list[tuple[Path, bool]]:
    """Collect all files to lint. Returns (filepath, is_flat_file) pairs."""
    files: list[tuple[Path, bool]] = []

    for directory in SCAN_DIRS:
        if not directory.exists():
            continue
        for md_file in sorted(directory.glob("*.md")):
            files.append((md_file, False))

    for flat_file in SCAN_FILES:
        if flat_file.exists():
            files.append((flat_file, True))

    return files


def main() -> None:
    files = collect_files()

    if not files:
        print("No files found to lint.")
        return

    error_count = 0
    warning_count = 0
    files_with_errors = 0
    files_with_warnings = 0

    for filepath, is_flat_file in files:
        errors, warnings = lint_file(filepath, is_flat_file)
        rel_path = filepath.relative_to(VAULT_ROOT)

        if errors or warnings:
            print(f"{rel_path}:")
            for error in errors:
                print(f"  error: {error}")
            for warning in warnings:
                print(f"  warn:  {warning}")
            print()

        error_count += len(errors)
        warning_count += len(warnings)
        if errors:
            files_with_errors += 1
        if warnings and not errors:
            files_with_warnings += 1

    # Summary.
    total = len(files)
    clean = total - files_with_errors - files_with_warnings
    print(f"Scanned {total} files: {clean} clean, {files_with_errors} with errors, {files_with_warnings} with warnings only")
    print(f"  {error_count} error(s), {warning_count} warning(s)")

    if error_count:
        sys.exit(1)


if __name__ == "__main__":
    main()
