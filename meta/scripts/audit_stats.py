#!/usr/bin/env python3

"""Analyze the skill audit log and print a summary report.

Reads logs/skill_audit.jsonl and surfaces usage patterns:
skill frequency, outcome distribution, working directory breakdown,
and recent activity.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

VAULT_ROOT = Path(__file__).resolve().parent.parent.parent
AUDIT_LOG = VAULT_ROOT / "logs" / "skill_audit.jsonl"

RECENT_COUNT = 10


# --- Parsing ---


def load_entries() -> list[dict]:
    """Load all entries from the JSONL audit log."""
    if not AUDIT_LOG.exists():
        return []
    entries = []
    for line_number, line in enumerate(AUDIT_LOG.read_text().splitlines(), 1):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            entries.append(json.loads(stripped))
        except json.JSONDecodeError:
            print(f"  warning: skipping malformed line {line_number}", file=sys.stderr)
    return entries


# --- Report sections ---


def print_overview(entries: list[dict]) -> None:
    """Print total count and date range."""
    timestamps = [e.get("timestamp", "") for e in entries]
    dates = sorted(t[:10] for t in timestamps if len(t) >= 10)
    if dates:
        date_range = f" ({dates[0]} to {dates[-1]})"
    else:
        date_range = ""
    print(f"Skill audit: {len(entries)} invocation(s){date_range}")


def print_counter_section(title: str, counter: Counter) -> None:
    """Print a labeled frequency table, sorted descending."""
    if not counter:
        return
    print(f"\n{title}:")
    label_width = max(len(label) for label in counter)
    for label, count in counter.most_common():
        print(f"  {label:<{label_width}}  {count:>4}")


def print_recent(entries: list[dict]) -> None:
    """Print the last N entries as one-liners."""
    recent = entries[-RECENT_COUNT:]
    if not recent:
        return
    print(f"\nRecent activity (last {len(recent)}):")
    for entry in reversed(recent):
        timestamp = entry.get("timestamp", "")[:10]
        skill = entry.get("skill", "?")
        outcome = entry.get("outcome", "?")
        context = entry.get("context", {})
        working_directory = context.get("working_directory", "?")
        topic = context.get("topic", "")
        # Truncate topic to keep lines scannable.
        if len(topic) > 40:
            topic = topic[:37] + "..."
        print(f"  {timestamp}  {skill:<20s}  {outcome:<10s}  {working_directory:<16s}  \"{topic}\"")


# --- Main ---


def main() -> None:
    entries = load_entries()

    if not entries:
        print("No entries in the skill audit log.")
        return

    print_overview(entries)

    skill_counts = Counter(e.get("skill", "unknown") for e in entries)
    print_counter_section("By skill", skill_counts)

    outcome_counts = Counter(e.get("outcome", "unknown") for e in entries)
    print_counter_section("By outcome", outcome_counts)

    directory_counts = Counter(
        e.get("context", {}).get("working_directory", "unknown") for e in entries
    )
    print_counter_section("By working directory", directory_counts)

    print_recent(entries)


if __name__ == "__main__":
    main()
