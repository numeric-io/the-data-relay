#!/usr/bin/env python3

"""Import Claude Code insights report into the Data Relay vault.

Reads the generated report from ~/.claude/usage-data/report.html,
extracts the date range from the subtitle, and copies it to the
insights/ directory with a standardized name.

Naming convention:
  insights_<month_start>_<month_end>.html
  insights_<month>.html  (if start and end are in the same month)

Examples:
  2025-12-29 to 2026-02-06 -> insights_dec2025_feb2026.html
  2026-01-03 to 2026-01-28 -> insights_jan2026.html

Re-importing the same range appends a version suffix:
  insights_dec2025_feb2026.html    (first)
  insights_dec2025_feb2026_2.html  (second)
  insights_dec2025_feb2026_3.html  (third)
"""

from __future__ import annotations

import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

REPORT_PATH = Path.home() / ".claude" / "usage-data" / "report.html"
VAULT_ROOT = Path(__file__).resolve().parent.parent.parent
INSIGHTS_DIR = VAULT_ROOT / "local" / "insights"

SUBTITLE_PATTERN = re.compile(
    r'class="subtitle">[^|]+\|\s*(\d{4}-\d{2}-\d{2})\s+to\s+(\d{4}-\d{2}-\d{2})'
)


def extract_date_range(html: str) -> tuple[datetime, datetime] | None:
    """Extract the start and end dates from the report subtitle."""
    match = SUBTITLE_PATTERN.search(html)
    if not match:
        return None
    start = datetime.strptime(match.group(1), "%Y-%m-%d")
    end = datetime.strptime(match.group(2), "%Y-%m-%d")
    return start, end


def format_month(date: datetime) -> str:
    """Format a date as 'mon<year>', e.g. 'dec2025'."""
    return date.strftime("%b%Y").lower()


def build_filename(start: datetime, end: datetime) -> str:
    """Build the insights filename from the date range."""
    start_month = format_month(start)
    end_month = format_month(end)
    if start_month == end_month:
        return f"insights_{start_month}.html"
    return f"insights_{start_month}_{end_month}.html"


def main() -> None:
    if not REPORT_PATH.exists():
        print(f"No report found at {REPORT_PATH}")
        sys.exit(1)

    html = REPORT_PATH.read_text()
    date_range = extract_date_range(html)
    if not date_range:
        print("Could not extract date range from report subtitle.")
        sys.exit(1)

    start, end = date_range
    filename = build_filename(start, end)
    dest = INSIGHTS_DIR / filename

    if dest.exists():
        stem = dest.stem
        version = 2
        while (INSIGHTS_DIR / f"{stem}_{version}.html").exists():
            version += 1
        filename = f"{stem}_{version}.html"
        dest = INSIGHTS_DIR / filename

    INSIGHTS_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPORT_PATH, dest)
    print(f"Imported: {filename}")
    print(f"  Date range: {start.strftime('%Y-%m-%d')} to {end.strftime('%Y-%m-%d')}")


if __name__ == "__main__":
    main()
