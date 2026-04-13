#!/usr/bin/env python3
"""Quick stats about the knowledge base.

Usage:
    python tools/stats.py
"""

from pathlib import Path

WIKI_DIR = Path(__file__).parent.parent / "wiki"
RAW_DIR = Path(__file__).parent.parent / "raw"


def main():
    raw_count = len([f for f in RAW_DIR.iterdir() if not f.name.startswith(".")]) if RAW_DIR.exists() else 0

    total_words = 0
    total_articles = 0
    by_section = {}

    for md in WIKI_DIR.rglob("*.md"):
        text = md.read_text(encoding="utf-8")
        words = len(text.split())
        total_words += words
        total_articles += 1

        section = md.parent.name if md.parent != WIKI_DIR else "root"
        by_section[section] = by_section.get(section, 0) + 1

    print("Knowledge Base Stats")
    print("=" * 40)
    print(f"  Raw sources:     {raw_count}")
    print(f"  Wiki articles:   {total_articles}")
    print(f"  Total words:     {total_words:,}")
    print()

    if by_section:
        print("  By section:")
        for section, count in sorted(by_section.items()):
            print(f"    {section}: {count}")
    print()


if __name__ == "__main__":
    main()
