#!/usr/bin/env python3
"""BM25 search engine over the wiki. Use directly or hand off to an LLM as a tool.

Usage:
    python tools/search.py "query terms"
    python tools/search.py --top 5 "transformer attention"
    python tools/search.py --dir wiki/concepts "specific topic"
    python tools/search.py --min-confidence 0.7 "governance"
    python tools/search.py --category concepts "prompt injection"
    python tools/search.py --after 2026-01-01 "NIST standards"
"""

import argparse
import math
import re
import sys
from collections import Counter
from pathlib import Path

from kb_utils import WIKI_DIR, parse_frontmatter, parse_date, stem, tokenize as _base_tokenize


def tokenize(text: str) -> list[str]:
    """Tokenize with stemming for better recall."""
    return [stem(w) for w in _base_tokenize(text)]


def load_documents(search_dir: Path | None = None) -> dict[str, str]:
    root = search_dir or WIKI_DIR
    docs = {}
    for md in root.rglob("*.md"):
        try:
            docs[str(md.relative_to(WIKI_DIR.parent))] = md.read_text(encoding="utf-8")
        except Exception:
            continue
    return docs


def filter_documents(docs: dict[str, str], min_confidence: float | None = None,
                     after: str | None = None, before: str | None = None,
                     category: str | None = None) -> dict[str, str]:
    """Filter documents by frontmatter metadata."""
    filtered = {}
    after_date = parse_date(after) if after else None
    before_date = parse_date(before) if before else None

    for path, text in docs.items():
        # Category filter (by subdirectory)
        if category:
            if f"wiki/{category}/" not in path:
                continue

        fm = parse_frontmatter(text)

        # Confidence filter
        if min_confidence is not None:
            conf = fm.get("confidence", 1.0) if fm else 1.0
            if conf < min_confidence:
                continue

        # Date filters
        if after_date or before_date:
            created_str = fm.get("created", "") if fm else ""
            created = parse_date(str(created_str)) if created_str else None
            if after_date and (created is None or created < after_date):
                continue
            if before_date and (created is None or created > before_date):
                continue

        filtered[path] = text
    return filtered


def bm25_score(query_tokens: list[str], doc_tokens: list[str],
               doc_freq: dict[str, int], n_docs: int, avgdl: float,
               k1: float = 1.5, b: float = 0.75) -> float:
    """Okapi BM25 scoring function."""
    score = 0.0
    dl = len(doc_tokens)
    freq = Counter(doc_tokens)
    for term in query_tokens:
        tf = freq.get(term, 0)
        if tf == 0:
            continue
        df = doc_freq.get(term, 0)
        idf = math.log((n_docs - df + 0.5) / (df + 0.5) + 1)
        numerator = tf * (k1 + 1)
        denominator = tf + k1 * (1 - b + b * dl / avgdl) if avgdl > 0 else tf + k1
        score += idf * numerator / denominator
    return score


def search(query: str, top_k: int = 10, search_dir: Path | None = None,
           min_confidence: float | None = None, after: str | None = None,
           before: str | None = None, category: str | None = None) -> list[tuple[str, float, str]]:
    docs = load_documents(search_dir)
    if not docs:
        return []

    # Apply filters
    if any(f is not None for f in [min_confidence, after, before, category]):
        docs = filter_documents(docs, min_confidence, after, before, category)
    if not docs:
        return []

    query_tokens = tokenize(query)
    if not query_tokens:
        return []

    # Tokenize all documents
    doc_tokens = {path: tokenize(text) for path, text in docs.items()}

    # Compute document frequencies
    doc_freq: dict[str, int] = {}
    for tokens in doc_tokens.values():
        seen = set(tokens)
        for t in seen:
            doc_freq[t] = doc_freq.get(t, 0) + 1

    # Average document length
    n_docs = len(doc_tokens)
    avgdl = sum(len(t) for t in doc_tokens.values()) / n_docs if n_docs > 0 else 0

    # Score each document
    results = []
    for path, tokens in doc_tokens.items():
        score = bm25_score(query_tokens, tokens, doc_freq, n_docs, avgdl)
        if score > 0:
            text = docs[path]
            snippet = _best_snippet(text, query_tokens)
            results.append((path, score, snippet))

    results.sort(key=lambda x: x[1], reverse=True)
    return results[:top_k]


def _best_snippet(text: str, query_tokens: list[str], window: int = 200) -> str:
    text_lower = text.lower()
    best_pos = 0
    best_count = 0
    for i in range(0, len(text_lower), 50):
        chunk = text_lower[i: i + window]
        count = sum(chunk.count(t) for t in query_tokens)
        if count > best_count:
            best_count = count
            best_pos = i
    snippet = text[best_pos: best_pos + window].strip()
    return snippet.replace("\n", " ")


def main():
    parser = argparse.ArgumentParser(description="Search the wiki (BM25)")
    parser.add_argument("query", help="Search query")
    parser.add_argument("--top", type=int, default=10, help="Number of results")
    parser.add_argument("--dir", type=str, default=None, help="Subdirectory to search")
    parser.add_argument("--min-confidence", type=float, default=None, help="Min confidence filter")
    parser.add_argument("--after", type=str, default=None, help="Only docs created after YYYY-MM-DD")
    parser.add_argument("--before", type=str, default=None, help="Only docs created before YYYY-MM-DD")
    parser.add_argument("--category", type=str, default=None, help="Filter by category (concepts, sources, queries)")
    args = parser.parse_args()

    search_dir = Path(args.dir) if args.dir else None
    results = search(args.query, args.top, search_dir,
                     args.min_confidence, args.after, args.before, args.category)

    if not results:
        print("No results found.")
        sys.exit(0)

    for i, (path, score, snippet) in enumerate(results, 1):
        print(f"\n{'=' * 60}")
        print(f"  [{i}] {path}  (score: {score:.4f})")
        print(f"  {snippet[:150]}...")
    print()


if __name__ == "__main__":
    main()
