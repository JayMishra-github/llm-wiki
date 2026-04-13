#!/usr/bin/env python3
"""Source grounding audit. Checks that Key Points in concept articles cite sources.

Citation format: ^[source-name] at end of bullet points.

Usage:
    python tools/ground.py                     # audit all concept articles
    python tools/ground.py --article NAME      # audit a specific article
    python tools/ground.py --min-coverage 80   # flag articles below threshold
"""

import argparse
import re
from pathlib import Path

from kb_utils import CONCEPTS_DIR, extract_section, find_wikilinks


def extract_key_points(text: str) -> list[str]:
    """Parse the ## Key Points section, return each bullet as a string."""
    section = extract_section(text, "Key Points")
    if not section:
        return []
    bullets = []
    for line in section.splitlines():
        stripped = line.strip()
        if stripped.startswith("- "):
            bullets.append(stripped[2:])
    return bullets


def extract_citations(bullet: str) -> list[str]:
    """Find all ^[source-name] markers in a bullet."""
    return re.findall(r"\^\[([^\]]+)\]", bullet)


def get_article_sources(text: str) -> set[str]:
    """Get source names from the ## Sources section."""
    section = extract_section(text, "Sources")
    return set(find_wikilinks(section))


def audit_article(path: Path) -> dict:
    """Audit grounding coverage for a single concept article."""
    text = path.read_text(encoding="utf-8")
    key_points = extract_key_points(text)
    sources = get_article_sources(text)

    total = len(key_points)
    grounded = 0
    ungrounded = []
    invalid_citations = []

    for point in key_points:
        citations = extract_citations(point)
        if citations:
            grounded += 1
            for c in citations:
                if c not in sources:
                    invalid_citations.append(f"^[{c}] not in Sources section")
        else:
            ungrounded.append(point[:100] + ("..." if len(point) > 100 else ""))

    return {
        "name": path.stem,
        "total": total,
        "grounded": grounded,
        "ungrounded": ungrounded,
        "invalid_citations": invalid_citations,
        "coverage_pct": (grounded / total * 100) if total > 0 else 0.0,
    }


def main():
    parser = argparse.ArgumentParser(description="Audit source grounding in concept articles")
    parser.add_argument("--article", type=str, default=None, help="Audit a specific article (stem name)")
    parser.add_argument("--min-coverage", type=float, default=0, help="Flag articles below this coverage %%")
    args = parser.parse_args()

    if not CONCEPTS_DIR.exists():
        print("No concepts directory found.")
        return

    if args.article:
        path = CONCEPTS_DIR / f"{args.article}.md"
        if not path.exists():
            print(f"Article not found: {path}")
            return
        articles = [path]
    else:
        articles = sorted(CONCEPTS_DIR.glob("*.md"))

    print("Grounding Coverage Report:\n")

    total_points = 0
    total_grounded = 0
    below_threshold = []

    for path in articles:
        result = audit_article(path)
        total_points += result["total"]
        total_grounded += result["grounded"]

        if result["total"] == 0:
            print(f"  {result['name']}: no Key Points section")
            continue

        status = f"{result['grounded']}/{result['total']} grounded ({result['coverage_pct']:.1f}%)"
        print(f"  {result['name']}: {status}")

        for point in result["ungrounded"]:
            print(f"    UNGROUNDED: \"{point}\"")
        for inv in result["invalid_citations"]:
            print(f"    INVALID: {inv}")

        if result["coverage_pct"] < args.min_coverage:
            below_threshold.append(result["name"])

    overall = (total_grounded / total_points * 100) if total_points > 0 else 0
    print(f"\nSummary: {total_grounded}/{total_points} total key points grounded ({overall:.1f}%)")

    if args.min_coverage > 0 and below_threshold:
        print(f"Articles below {args.min_coverage}% coverage: {len(below_threshold)}/{len(articles)}")
        for name in below_threshold:
            print(f"  - {name}")

    print()


if __name__ == "__main__":
    main()
