#!/usr/bin/env python3
"""Shared utilities for KB tools. Avoids duplication across lint, search, graph, ground."""

import re
from datetime import date
from pathlib import Path

# Shared paths
KB_DIR = Path(__file__).parent.parent
WIKI_DIR = KB_DIR / "wiki"
RAW_DIR = KB_DIR / "raw"
CONCEPTS_DIR = WIKI_DIR / "concepts"
SOURCES_DIR = WIKI_DIR / "sources"
QUERIES_DIR = WIKI_DIR / "queries"
GRAPH_DIR = WIKI_DIR / "graph"


def find_wikilinks(text: str) -> list[str]:
    """Extract [[target]] from text, ignoring optional |display part."""
    return re.findall(r"\[\[([^\]|]+?)(?:\|[^\]]+?)?\]\]", text)


def parse_frontmatter(text: str) -> dict | None:
    """Parse YAML frontmatter from markdown text. Returns None if no frontmatter."""
    if not text.startswith("---"):
        return None
    parts = text.split("---", 2)
    if len(parts) < 3:
        return None
    fm = {}
    for line in parts[1].strip().splitlines():
        m = re.match(r"^(\w+):\s*(.+)$", line.strip())
        if m:
            key, val = m.group(1), m.group(2).strip()
            # Auto-cast types
            if re.match(r"^\d+\.\d+$", val):
                fm[key] = float(val)
            elif re.match(r"^\d+$", val):
                fm[key] = int(val)
            else:
                fm[key] = val
    return fm if fm else None


def strip_frontmatter(text: str) -> str:
    """Return text without the YAML frontmatter block."""
    if not text.startswith("---"):
        return text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return text
    return parts[2].lstrip("\n")


def parse_date(s: str) -> date | None:
    """Parse a YYYY-MM-DD date string."""
    try:
        parts = s.split("-")
        return date(int(parts[0]), int(parts[1]), int(parts[2]))
    except (ValueError, IndexError):
        return None


def tokenize(text: str) -> list[str]:
    """Simple word tokenizer, lowercased."""
    return re.findall(r"\w+", text.lower())


def stem(word: str) -> str:
    """Simple suffix-stripping stemmer. No external dependencies."""
    if len(word) <= 3:
        return word
    # Order matters — check longer suffixes first
    suffixes = [
        ("ization", "ize"), ("ational", "ate"), ("fulness", "ful"),
        ("ousness", "ous"), ("iveness", "ive"), ("ibility", "ible"),
        ("ation", "ate"), ("ness", ""), ("ment", ""), ("able", ""),
        ("ible", ""), ("tion", ""), ("sion", ""), ("ling", ""),
        ("ies", "y"), ("ing", ""), ("ed", ""), ("es", ""), ("s", ""),
    ]
    for suffix, replacement in suffixes:
        if word.endswith(suffix) and len(word) - len(suffix) + len(replacement) >= 3:
            return word[: -len(suffix)] + replacement
    return word


def extract_section(text: str, heading: str) -> str:
    """Extract content under a ## heading until the next ## heading or EOF."""
    pattern = rf"^## {re.escape(heading)}\s*\n(.*?)(?=^## |\Z)"
    m = re.search(pattern, text, re.MULTILINE | re.DOTALL)
    return m.group(1).strip() if m else ""
