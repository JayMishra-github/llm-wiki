#!/usr/bin/env python3
"""Wiki health check / linter. Finds issues and suggests improvements.

Usage:
    python tools/lint.py             # standard health check
    python tools/lint.py --decay     # include decay report + consolidation suggestions
"""

import argparse
from datetime import date
from pathlib import Path

from kb_utils import (
    WIKI_DIR, RAW_DIR, CONCEPTS_DIR,
    find_wikilinks, parse_frontmatter, strip_frontmatter, tokenize,
)


def collect_articles() -> dict[str, Path]:
    """Map article names (stem) to file paths."""
    articles = {}
    for md in WIKI_DIR.rglob("*.md"):
        articles[md.stem] = md
    return articles


def check_broken_links(articles: dict[str, Path]) -> list[str]:
    issues = []
    for name, path in articles.items():
        text = path.read_text(encoding="utf-8")
        for link in find_wikilinks(text):
            target = link.strip()
            if target not in articles:
                issues.append(f"BROKEN LINK: [[{target}]] in {path.relative_to(WIKI_DIR.parent)}")
    return issues


def check_orphans(articles: dict[str, Path]) -> list[str]:
    """Articles with no inbound links (except index files)."""
    all_targets = set()
    index_files = {"_index", "_summary"}

    for name, path in articles.items():
        text = path.read_text(encoding="utf-8")
        for link in find_wikilinks(text):
            all_targets.add(link.strip())

    issues = []
    for name in articles:
        if name in index_files:
            continue
        if name not in all_targets:
            issues.append(f"ORPHAN: {name} — no articles link to it")
    return issues


def check_empty_articles(articles: dict[str, Path]) -> list[str]:
    issues = []
    for name, path in articles.items():
        text = path.read_text(encoding="utf-8").strip()
        if len(text) < 50:
            issues.append(f"EMPTY: {path.relative_to(WIKI_DIR.parent)} — only {len(text)} chars")
    return issues


def check_missing_sources() -> list[str]:
    """Raw files without corresponding source summaries."""
    issues = []
    sources_dir = WIKI_DIR / "sources"
    source_stems = {p.stem for p in sources_dir.glob("*.md")} if sources_dir.exists() else set()

    if RAW_DIR.exists():
        for raw_file in RAW_DIR.iterdir():
            if raw_file.name.startswith("."):
                continue
            if raw_file.stem not in source_stems:
                issues.append(f"UNCOMPILED: {raw_file.name} — no source summary in wiki/sources/")
    return issues


def check_frontmatter(articles: dict[str, Path]) -> list[str]:
    """Validate YAML frontmatter on concept articles."""
    issues = []
    if not CONCEPTS_DIR.exists():
        return issues

    for path in CONCEPTS_DIR.glob("*.md"):
        text = path.read_text(encoding="utf-8")
        fm = parse_frontmatter(text)
        name = path.name

        if fm is None:
            issues.append(f"MISSING_FRONTMATTER: {name}")
            continue

        # Validate confidence
        conf = fm.get("confidence")
        if conf is None:
            issues.append(f"MISSING_FIELD: {name} — confidence")
        elif not isinstance(conf, (int, float)) or conf < 0 or conf > 1:
            issues.append(f"INVALID_FIELD: {name} — confidence must be 0-1, got {conf}")

        # Validate last_confirmed
        lc = fm.get("last_confirmed")
        if lc is None:
            issues.append(f"MISSING_FIELD: {name} — last_confirmed")
        elif isinstance(lc, str):
            from kb_utils import parse_date
            if parse_date(lc) is None:
                issues.append(f"INVALID_FIELD: {name} — last_confirmed not a valid date: {lc}")

        # Validate source_count
        sc = fm.get("source_count")
        if sc is None:
            issues.append(f"MISSING_FIELD: {name} — source_count")
        elif not isinstance(sc, int) or sc < 0:
            issues.append(f"INVALID_FIELD: {name} — source_count must be non-negative int, got {sc}")

        # Validate created
        cr = fm.get("created")
        if cr is None:
            issues.append(f"MISSING_FIELD: {name} — created")

    return issues


def check_decay(articles: dict[str, Path]) -> list[str]:
    """Check for stale and low-confidence articles. Returns decay report lines."""
    from kb_utils import parse_date
    today = date.today()
    report = []
    scores = []

    if not CONCEPTS_DIR.exists():
        return report

    for path in sorted(CONCEPTS_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        fm = parse_frontmatter(text)
        if fm is None:
            continue

        name = path.stem
        confidence = fm.get("confidence", 0.5)
        lc = fm.get("last_confirmed", "")
        lc_date = parse_date(str(lc)) if lc else None
        days_since = (today - lc_date).days if lc_date else 999

        decay = min(1.0, (days_since / 365) * (1 - confidence))
        scores.append((name, decay, days_since, confidence))

        if days_since >= 60:
            report.append(f"STALE: {name} — {days_since} days since confirmed (decay: {decay:.2f})")
        if confidence < 0.5:
            report.append(f"LOW_CONFIDENCE: {name} — confidence {confidence} (decay: {decay:.2f})")

    return report, scores


def suggest_consolidation(articles: dict[str, Path]) -> list[str]:
    """Find concept articles with high token overlap."""
    suggestions = []
    if not CONCEPTS_DIR.exists():
        return suggestions

    concept_files = sorted(CONCEPTS_DIR.glob("*.md"))
    token_sets = {}
    for path in concept_files:
        text = strip_frontmatter(path.read_text(encoding="utf-8"))
        token_sets[path.stem] = set(tokenize(text))

    names = list(token_sets.keys())
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = token_sets[names[i]], token_sets[names[j]]
            if not a or not b:
                continue
            jaccard = len(a & b) / len(a | b)
            if jaccard > 0.3:
                suggestions.append(
                    f"CONSOLIDATE: {names[i]} + {names[j]} — {jaccard:.0%} token overlap"
                )

    return suggestions


def compute_stats(articles: dict[str, Path]) -> dict:
    total_words = 0
    total_links = 0
    for path in articles.values():
        text = path.read_text(encoding="utf-8")
        total_words += len(text.split())
        total_links += len(find_wikilinks(text))

    return {
        "total_articles": len(articles),
        "total_words": total_words,
        "total_wikilinks": total_links,
        "concepts": len(list(CONCEPTS_DIR.glob("*.md"))) if CONCEPTS_DIR.exists() else 0,
        "sources": len(list((WIKI_DIR / "sources").glob("*.md"))) if (WIKI_DIR / "sources").exists() else 0,
        "queries": len(list((WIKI_DIR / "queries").glob("*.md"))) if (WIKI_DIR / "queries").exists() else 0,
        "raw_files": len([f for f in RAW_DIR.iterdir() if not f.name.startswith(".")]) if RAW_DIR.exists() else 0,
    }


def main():
    parser = argparse.ArgumentParser(description="Lint the wiki")
    parser.add_argument("--decay", action="store_true", help="Include decay report")
    args = parser.parse_args()

    articles = collect_articles()
    all_issues = []

    print("Running wiki health check...\n")

    # Structural checks
    all_issues.extend(check_broken_links(articles))
    all_issues.extend(check_orphans(articles))
    all_issues.extend(check_empty_articles(articles))
    all_issues.extend(check_missing_sources())
    all_issues.extend(check_frontmatter(articles))

    # Stats
    stats = compute_stats(articles)
    print(f"  Articles: {stats['total_articles']} ({stats['concepts']} concepts, {stats['sources']} sources, {stats['queries']} queries)")
    print(f"  Words: {stats['total_words']:,}")
    print(f"  Wikilinks: {stats['total_wikilinks']}")
    print(f"  Raw files: {stats['raw_files']}")
    print()

    if all_issues:
        print(f"Found {len(all_issues)} issue(s):\n")
        for issue in all_issues:
            print(f"  - {issue}")
    else:
        print("No issues found.")

    # Decay report
    if args.decay:
        print("\n" + "=" * 60)
        print("Decay Report:\n")

        decay_issues, scores = check_decay(articles)
        if decay_issues:
            for issue in decay_issues:
                print(f"  - {issue}")
        else:
            print("  No stale or low-confidence articles.")

        consolidation = suggest_consolidation(articles)
        if consolidation:
            print(f"\n  Consolidation suggestions:\n")
            for s in consolidation:
                print(f"  - {s}")

        if scores:
            print(f"\n  Decay scores (descending):\n")
            for name, decay, days, conf in sorted(scores, key=lambda x: x[1], reverse=True):
                print(f"    {decay:.3f}  {name} ({days}d, conf={conf})")

    print()


if __name__ == "__main__":
    main()
