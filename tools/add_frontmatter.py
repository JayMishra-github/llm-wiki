#!/usr/bin/env python3
"""One-time migration: add YAML frontmatter to all concept articles.

Usage:
    python tools/add_frontmatter.py          # add frontmatter to all concepts
    python tools/add_frontmatter.py --dry-run # preview without writing
"""

import argparse
import os
from datetime import date
from pathlib import Path

from kb_utils import CONCEPTS_DIR, find_wikilinks, extract_section, parse_frontmatter


def count_sources(text: str) -> int:
    """Count wikilinks in the ## Sources section."""
    section = extract_section(text, "Sources")
    return len(find_wikilinks(section))


def compute_confidence(source_count: int) -> float:
    """Heuristic: more sources = higher confidence, capped at 1.0."""
    return round(min(1.0, source_count * 0.15 + 0.1), 2)


def get_file_date(path: Path) -> str:
    """Get file modification date as YYYY-MM-DD."""
    mtime = os.path.getmtime(path)
    return date.fromtimestamp(mtime).isoformat()


def add_frontmatter_to_file(path: Path, dry_run: bool = False) -> str:
    """Add frontmatter to a concept article. Returns status message."""
    text = path.read_text(encoding="utf-8")

    # Skip if already has frontmatter
    if parse_frontmatter(text) is not None:
        return f"  SKIP (already has frontmatter): {path.name}"

    source_count = count_sources(text)
    confidence = compute_confidence(source_count)
    file_date = get_file_date(path)

    frontmatter = (
        f"---\n"
        f"confidence: {confidence}\n"
        f"last_confirmed: {file_date}\n"
        f"source_count: {source_count}\n"
        f"created: {file_date}\n"
        f"---\n\n"
    )

    if not dry_run:
        path.write_text(frontmatter + text, encoding="utf-8")

    action = "WOULD ADD" if dry_run else "ADDED"
    return f"  {action}: {path.name} (confidence={confidence}, sources={source_count})"


def main():
    parser = argparse.ArgumentParser(description="Add frontmatter to concept articles")
    parser.add_argument("--dry-run", action="store_true", help="Preview without writing")
    args = parser.parse_args()

    if not CONCEPTS_DIR.exists():
        print("No concepts directory found.")
        return

    articles = sorted(CONCEPTS_DIR.glob("*.md"))
    print(f"Processing {len(articles)} concept articles...\n")

    for path in articles:
        msg = add_frontmatter_to_file(path, dry_run=args.dry_run)
        print(msg)

    print(f"\nDone.{' (dry run — no files changed)' if args.dry_run else ''}")


if __name__ == "__main__":
    main()
