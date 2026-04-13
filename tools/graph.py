#!/usr/bin/env python3
"""Knowledge graph generator. Extracts typed relationships from concept articles
and generates clickable relationship files for Obsidian.

Usage:
    python tools/graph.py              # generate all relationship files
    python tools/graph.py --dry-run    # preview without writing
    python tools/graph.py --stats      # show graph statistics
    python tools/graph.py --inject     # add Dataview query blocks to concept articles
"""

import argparse
import re
from pathlib import Path

from kb_utils import (
    CONCEPTS_DIR, GRAPH_DIR, SOURCES_DIR,
    extract_section, find_wikilinks, parse_frontmatter, strip_frontmatter,
)


RELATIONSHIP_KEYWORDS = {
    "threatens": ["risk", "threat", "attack", "exploit", "vulnerab", "breach", "compromise"],
    "categorizes": ["framework", "standard", "taxonomy", "classif", "catalog"],
    "mitigates": ["mitigat", "defend", "protect", "address", "prevent", "safeguard", "control"],
    "enables": ["enable", "vector", "entry point", "pathway", "bridge", "lead to"],
    "complements": ["align", "complement", "map", "overlap", "extend", "build on"],
    "regulates": ["regulat", "compliance", "enforce", "mandate", "require", "penalty"],
}


def classify_relationship(description: str) -> str:
    """Map prose description to a relationship type via keyword matching."""
    desc_lower = description.lower()
    best_type = "relates_to"
    best_count = 0
    for rel_type, keywords in RELATIONSHIP_KEYWORDS.items():
        count = sum(1 for kw in keywords if kw in desc_lower)
        if count > best_count:
            best_count = count
            best_type = rel_type
    return best_type


def extract_relationships(path: Path) -> list[dict]:
    """Parse ## Related section for relationships."""
    text = path.read_text(encoding="utf-8")
    section = extract_section(text, "Related")
    if not section:
        return []

    relationships = []
    from_name = path.stem
    for line in section.splitlines():
        stripped = line.strip()
        if not stripped.startswith("- "):
            continue
        # Extract [[target]] and description
        links = find_wikilinks(stripped)
        if not links:
            continue
        target = links[0]
        # Get description after the wikilink
        desc_match = re.search(r"\]\]\s*[—–-]\s*(.+)", stripped)
        description = desc_match.group(1).strip() if desc_match else ""
        relationships.append({
            "from": from_name,
            "to": target,
            "description": description,
            "relationship": classify_relationship(description),
        })
    return relationships


def compute_strength(from_name: str, to_name: str, all_rels: list[dict],
                     article_sources: dict[str, set[str]], article_texts: dict[str, str]) -> float:
    """Compute relationship strength from multiple signals."""
    strength = 0.3  # base

    # Bidirectional link bonus
    reverse_exists = any(r["from"] == to_name and r["to"] == from_name for r in all_rels)
    if reverse_exists:
        strength += 0.3

    # Shared sources bonus
    from_sources = article_sources.get(from_name, set())
    to_sources = article_sources.get(to_name, set())
    shared = len(from_sources & to_sources)
    strength += min(0.3, shared * 0.1)

    # Evidence mentions: how many times to_name appears in from_article body
    from_text = article_texts.get(from_name, "").lower()
    # Convert kebab-case to words for matching
    to_words = to_name.replace("-", " ")
    mentions = from_text.count(to_words)
    strength += min(0.3, mentions * 0.1)

    return round(min(1.0, strength), 2)


def extract_evidence(from_path: Path, to_name: str) -> list[str]:
    """Find sentences mentioning the target concept. Return up to 5 snippets."""
    text = strip_frontmatter(from_path.read_text(encoding="utf-8"))
    to_words = to_name.replace("-", " ").lower()
    to_title_words = set(to_words.split()) - {"ai", "and", "the", "of", "for", "in", "a", "an"}

    evidence = []
    # Split into lines and filter to prose (skip headings, links sections, code blocks)
    lines = text.splitlines()
    prose_lines = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("#") or stripped.startswith("```"):
            continue
        if stripped.startswith("- [[") and "—" in stripped:
            continue  # Skip Related/Sources section entries
        if len(stripped) > 20:
            prose_lines.append(stripped)

    # Split prose into sentences
    prose = " ".join(prose_lines)
    sentences = re.split(r"(?<=[.!?])\s+", prose)
    for sentence in sentences:
        s_lower = sentence.lower()
        if to_words in s_lower or f"[[{to_name}]]" in sentence:
            clean = sentence.strip().replace("\n", " ")
            # Don't truncate mid-wikilink
            if len(clean) > 180:
                # Find a safe truncation point
                cut = clean[:180].rfind(" ")
                if cut > 100:
                    clean = clean[:cut] + "..."
                else:
                    clean = clean[:180] + "..."
            if len(clean) > 20 and "[[" not in clean.split("]]")[-1].split("[[")[-1] if "[[" in clean else True:
                evidence.append(clean)
        elif to_title_words and len(to_title_words) >= 2:
            matches = sum(1 for w in to_title_words if w in s_lower)
            if matches >= len(to_title_words) * 0.7:
                clean = sentence.strip().replace("\n", " ")
                if len(clean) > 180:
                    cut = clean[:180].rfind(" ")
                    clean = clean[:cut] + "..." if cut > 100 else clean[:180] + "..."
                if len(clean) > 20:
                    evidence.append(clean)

    return evidence[:5]


def generate_relationship_file(rel: dict, strength: float, evidence: list[str]) -> str:
    """Generate markdown content for a relationship file."""
    from_title = rel["from"].replace("-", " ").title()
    to_title = rel["to"].replace("-", " ").title()

    lines = [
        "---",
        f"source: {rel['from']}",
        f"target: {rel['to']}",
        f"relationship: {rel['relationship']}",
        f"strength: {strength}",
        f"evidence_count: {len(evidence)}",
        "---",
        "",
        f"# {from_title} → {to_title}",
        "",
        "## Relationship",
        "",
        f"**Type:** {rel['relationship']}  ",
        f"**Strength:** {strength}  ",
        "",
        rel["description"] if rel["description"] else f"{from_title} {rel['relationship']} {to_title}.",
        "",
        "## Evidence",
        "",
    ]

    if evidence:
        for e in evidence:
            lines.append(f"- {e}")
    else:
        lines.append("*No specific evidence extracted. See source articles for details.*")

    lines.extend([
        "",
        "## See Also",
        "",
        f"- [[{rel['from']}]]",
        f"- [[{rel['to']}]]",
    ])

    return "\n".join(lines) + "\n"


def inject_dataview_blocks():
    """Add Dataview query block to concept articles that don't have one."""
    if not CONCEPTS_DIR.exists():
        return

    dataview_block = (
        "\n## Knowledge Graph\n\n"
        "```dataview\n"
        'TABLE relationship AS "Type", strength AS "Strength", evidence_count AS "Evidence"\n'
        'FROM "wiki/graph"\n'
        "WHERE contains(source, this.file.name) OR contains(target, this.file.name)\n"
        "SORT strength DESC\n"
        "```\n"
    )

    count = 0
    for path in sorted(CONCEPTS_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        if "## Knowledge Graph" in text:
            continue
        path.write_text(text.rstrip() + "\n" + dataview_block, encoding="utf-8")
        count += 1
        print(f"  INJECTED: {path.name}")

    print(f"\nAdded Dataview blocks to {count} articles.")


def main():
    parser = argparse.ArgumentParser(description="Generate knowledge graph relationship files")
    parser.add_argument("--dry-run", action="store_true", help="Preview without writing")
    parser.add_argument("--stats", action="store_true", help="Show graph statistics only")
    parser.add_argument("--inject", action="store_true", help="Add Dataview blocks to concept articles")
    args = parser.parse_args()

    if args.inject:
        inject_dataview_blocks()
        return

    if not CONCEPTS_DIR.exists():
        print("No concepts directory found.")
        return

    # Collect all relationships
    all_rels = []
    article_sources: dict[str, set[str]] = {}
    article_texts: dict[str, str] = {}

    for path in sorted(CONCEPTS_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        article_texts[path.stem] = strip_frontmatter(text)
        sources_section = extract_section(text, "Sources")
        article_sources[path.stem] = set(find_wikilinks(sources_section))
        rels = extract_relationships(path)
        all_rels.extend(rels)

    # Deduplicate (keep only one direction per pair, prefer the one with longer description)
    seen_pairs = {}
    for rel in all_rels:
        pair = tuple(sorted([rel["from"], rel["to"]]))
        key = (pair, rel["relationship"])
        if key not in seen_pairs or len(rel["description"]) > len(seen_pairs[key]["description"]):
            seen_pairs[key] = rel

    unique_rels = list(seen_pairs.values())

    if args.stats:
        print(f"Knowledge Graph Statistics:\n")
        print(f"  Concept articles: {len(article_texts)}")
        print(f"  Total relationships: {len(all_rels)}")
        print(f"  Unique relationships: {len(unique_rels)}")
        rel_types = {}
        for rel in unique_rels:
            rel_types[rel["relationship"]] = rel_types.get(rel["relationship"], 0) + 1
        print(f"\n  By type:")
        for t, c in sorted(rel_types.items(), key=lambda x: -x[1]):
            print(f"    {t}: {c}")
        return

    # Generate relationship files
    GRAPH_DIR.mkdir(parents=True, exist_ok=True)

    generated = 0
    for rel in unique_rels:
        strength = compute_strength(rel["from"], rel["to"], all_rels, article_sources, article_texts)
        from_path = CONCEPTS_DIR / f"{rel['from']}.md"
        evidence = extract_evidence(from_path, rel["to"]) if from_path.exists() else []
        content = generate_relationship_file(rel, strength, evidence)
        filename = f"{rel['from']}--{rel['relationship']}--{rel['to']}.md"
        filepath = GRAPH_DIR / filename

        if args.dry_run:
            print(f"  WOULD CREATE: {filename} (strength={strength}, evidence={len(evidence)})")
        else:
            filepath.write_text(content, encoding="utf-8")
            print(f"  CREATED: {filename} (strength={strength}, evidence={len(evidence)})")
        generated += 1

    action = "Would generate" if args.dry_run else "Generated"
    print(f"\n{action} {generated} relationship files in wiki/graph/")

    # Check for Dataview plugin
    obsidian_plugins = Path(__file__).parent.parent / ".obsidian" / "plugins" / "dataview"
    if not obsidian_plugins.exists():
        print("\n  NOTE: Install the Dataview plugin in Obsidian for relationship tables.")
        print("  Settings > Community Plugins > Browse > 'Dataview' > Install > Enable")


if __name__ == "__main__":
    main()
