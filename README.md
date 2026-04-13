# LLM Wiki — Personal Knowledge Base System

Build personal knowledge bases using LLMs. Based on [Andrej Karpathy's LLM Wiki pattern](https://karpathy.ai/blog/wiki.html), extended with confidence tracking, BM25 search, source grounding, decay detection, and a typed knowledge graph.

## Credits

Based on Andrej Karpathy's LLM Knowledge Base post. Extended with patterns from [rohitg00/agentmemory](https://github.com/rohitg00/agentmemory) (LLM Wiki v2).

## Features

### LLM-Compiled Wiki
Drop source documents (PDFs, articles, screenshots, notes) into `raw/` and ask your LLM to compile them. The agent reads each source, creates structured summaries in `wiki/sources/`, extracts concepts into `wiki/concepts/`, and links everything together with `[[wikilinks]]`.

### Confidence Metadata
Every concept article has YAML frontmatter tracking knowledge quality:
- **confidence** (0-1): how well-supported the article is across sources
- **last_confirmed**: when the article was last verified or updated
- **source_count**: number of sources backing the article
- **created**: article creation date

### BM25 Search with Filters
Full-text search with stemming, plus metadata filters:
- `--min-confidence 0.7` — only high-confidence articles
- `--after 2026-01-01` / `--before 2026-06-01` — date range
- `--category concepts` — restrict to a subdirectory

### Source Grounding Audit
Every Key Point bullet in a concept article must include an inline citation (`^[source-name]`). The grounding tool audits coverage and flags ungrounded claims, invalid citations, and articles below a coverage threshold.

### Decay Detection
The `--decay` flag on the linter identifies:
- **Stale articles** — not confirmed in 60+ days
- **Low confidence** — articles below 0.5 confidence
- **Consolidation candidates** — article pairs with 30%+ token overlap (Jaccard similarity)

Each article gets a decay score combining staleness and confidence.

### Typed Knowledge Graph
Relationship files in `wiki/graph/` connect concepts with typed, weighted edges:
- Relationship types: `threatens`, `categorizes`, `mitigates`, `enables`, `complements`, `regulates`, `relates_to`
- Strength computed from bidirectional links, shared sources, and evidence mentions
- Dataview integration shows relationship tables inside each concept article
- Color-coded graph view in Obsidian (concepts = blue, relationships = orange, sources = green)

## Quick Start

```bash
git clone <repo-url>
cd llm-wiki

# Open in Obsidian as a vault (File > Open Vault > Open folder as vault)

# Drop source documents into raw/
cp ~/papers/interesting-paper.pdf raw/
cp ~/notes/meeting-notes.md raw/

# Ask your LLM: "Compile new sources from raw/ into the wiki"
```

## Directory Structure

```
llm-wiki/
├── CLAUDE.md              # LLM agent instructions
├── README.md              # This file
├── LICENSE                # MIT license
├── .gitignore
├── .obsidian/
│   └── app.json           # Obsidian vault settings
├── raw/                   # Source documents (read-only, any format)
├── wiki/
│   ├── _index.md          # Master article index
│   ├── _summary.md        # Quick navigation for the LLM
│   ├── concepts/          # Concept articles (kebab-case.md)
│   ├── sources/           # Per-source summaries
│   ├── queries/           # Filed Q&A (YYYY-MM-DD-slug.md)
│   ├── visualizations/    # Charts, diagrams, Marp slides
│   └── graph/             # Typed relationship files
├── tools/
│   ├── kb_utils.py        # Shared utilities
│   ├── stats.py           # KB statistics
│   ├── compile.py         # Check compilation status
│   ├── search.py          # BM25 search with filters
│   ├── lint.py            # Health check + decay detection
│   ├── ground.py          # Source grounding audit
│   ├── graph.py           # Knowledge graph generator
│   └── add_frontmatter.py # One-time frontmatter migration
└── scripts/               # Custom automation scripts
```

## Tools Reference

All tools run from the repository root. They use relative paths automatically.

| Tool | Usage | Description |
|------|-------|-------------|
| `stats.py` | `python tools/stats.py` | Show article counts, word counts, section breakdown |
| `compile.py` | `python tools/compile.py` | List raw files pending compilation |
| `compile.py` | `python tools/compile.py --all` | Show all raw files with compilation status |
| `search.py` | `python tools/search.py "query"` | BM25 full-text search across the wiki |
| `search.py` | `python tools/search.py --min-confidence 0.7 "query"` | Search with confidence filter |
| `search.py` | `python tools/search.py --category concepts "query"` | Search within a subdirectory |
| `lint.py` | `python tools/lint.py` | Structural health check (broken links, orphans, missing sources) |
| `lint.py` | `python tools/lint.py --decay` | Include decay report and consolidation suggestions |
| `ground.py` | `python tools/ground.py` | Audit source grounding on all concept articles |
| `ground.py` | `python tools/ground.py --article NAME` | Audit a specific article |
| `ground.py` | `python tools/ground.py --min-coverage 80` | Flag articles below 80% citation coverage |
| `graph.py` | `python tools/graph.py` | Generate relationship files in `wiki/graph/` |
| `graph.py` | `python tools/graph.py --dry-run` | Preview without writing files |
| `graph.py` | `python tools/graph.py --stats` | Show graph statistics |
| `graph.py` | `python tools/graph.py --inject` | Add Dataview query blocks to concept articles |
| `add_frontmatter.py` | `python tools/add_frontmatter.py` | Add YAML frontmatter to articles missing it |
| `add_frontmatter.py` | `python tools/add_frontmatter.py --dry-run` | Preview frontmatter additions |

## Obsidian Setup

1. **Open as vault**: File > Open Vault > Open folder as vault > select the `llm-wiki` directory
2. **Install Dataview plugin**: Settings > Community Plugins > Turn on community plugins > Browse > search "Dataview" > Install > Enable
3. **Configure graph colors** (optional but recommended): Open the graph view (Ctrl/Cmd+G), click the settings icon, and add color groups:
   - `path:wiki/concepts` — Blue
   - `path:wiki/graph` — Orange
   - `path:wiki/sources` — Green

With this setup you will see:
- A colored graph where concept nodes (blue) are connected through relationship nodes (orange), with source nodes (green) clustered nearby
- Clickable relationship nodes that show the type, strength, and evidence for each connection
- Dataview tables inside each concept article listing all its relationships

## How It Works

The compilation pipeline flows in one direction:

```
raw/  ──────────►  wiki/sources/  ──────────►  wiki/concepts/  ──────────►  wiki/graph/
(source docs)      (one summary       (many-to-one              (typed
                    per source)         synthesis)                relationships)
```

1. **raw/ to wiki/sources/**: The LLM reads each source document and creates a structured summary with metadata (author, date, URL), key facts, and notable quotes.

2. **wiki/sources/ to wiki/concepts/**: The LLM identifies distinct concepts across sources and creates or updates concept articles. Multiple sources contribute to the same concept, with inline citations tracking which source said what.

3. **wiki/concepts/ to wiki/graph/**: The graph tool (`tools/graph.py`) reads the `## Related` section of each concept article, classifies relationship types via keyword matching, computes strength scores, extracts evidence sentences, and generates relationship files.

4. **Filed queries**: When you ask questions, the LLM synthesizes answers from the wiki and offers to save them as `wiki/queries/YYYY-MM-DD-slug.md`, which enriches the knowledge base over time.

## Article Format

Every concept article follows this template:

```markdown
---
confidence: 0.85
last_confirmed: 2026-04-06
source_count: 3
created: 2026-04-06
---

# Concept Name

> One-line summary of the concept.

## Overview
2-4 paragraphs explaining the concept.

## Key Points
- First key claim with citation ^[source-name]
- Second claim supported by multiple sources ^[source-a] ^[source-b]
- Third claim ^[source-name]

## Details
Deeper content organized by subheadings as needed.

## Related
- [[other-concept]] — how this concept relates to it
- [[another-concept]] — description of the relationship

## Sources
- [[source-filename]] — what this source contributed to this article

## Knowledge Graph
(auto-generated Dataview query block)
```

## Knowledge Graph

### Relationship Types

| Type | Meaning | Example |
|------|---------|---------|
| `threatens` | A poses a risk to B | vulnerability threatens system |
| `categorizes` | A is a framework/taxonomy containing B | framework categorizes technique |
| `mitigates` | A reduces the risk of B | defense mitigates attack |
| `enables` | A makes B possible or easier | tool enables workflow |
| `complements` | A and B work well together | method complements framework |
| `regulates` | A governs or constrains B | policy regulates practice |
| `relates_to` | General association (fallback) | concept relates to concept |

### How Strength Is Computed

Each relationship gets a strength score (0-1) from four signals:
- **Base**: 0.3 (every relationship starts here)
- **Bidirectional bonus**: +0.3 if both concepts link to each other
- **Shared sources**: +0.1 per shared source (max +0.3)
- **Evidence mentions**: +0.1 per mention of the target in the source article body (max +0.3)

### Browsing the Graph

- **Graph view**: Open Obsidian's graph view (Ctrl/Cmd+G). Orange nodes are relationship files — click them to see the evidence and strength.
- **Dataview tables**: Each concept article has a `## Knowledge Graph` section with a table listing all relationships involving that concept.
- **CLI**: Run `python tools/graph.py --stats` for a summary of relationship types and counts.

## CLI Examples

```bash
# Check what needs compiling
python tools/compile.py

# Get an overview of the KB
python tools/stats.py

# Search for a topic
python tools/search.py "machine learning"

# Search only high-confidence concept articles
python tools/search.py --min-confidence 0.8 --category concepts "neural networks"

# Run a health check
python tools/lint.py

# Check for stale articles and consolidation opportunities
python tools/lint.py --decay

# Audit citation coverage
python tools/ground.py

# Flag articles with less than 80% grounded claims
python tools/ground.py --min-coverage 80

# Generate the knowledge graph
python tools/graph.py

# Preview graph changes without writing
python tools/graph.py --dry-run

# Add Dataview blocks to concept articles
python tools/graph.py --inject
```

## Extending

### Adding New Relationship Types

Edit `RELATIONSHIP_KEYWORDS` in `tools/graph.py`:

```python
RELATIONSHIP_KEYWORDS = {
    "threatens": ["risk", "threat", ...],
    "your_new_type": ["keyword1", "keyword2", ...],
    ...
}
```

The classifier uses keyword matching — whichever type has the most keyword hits in the relationship description wins. `relates_to` is the fallback when no keywords match.

### Custom Lint Checks

Add new check functions in `tools/lint.py` following the pattern:

```python
def check_your_rule(articles: dict[str, Path]) -> list[str]:
    issues = []
    # ... your logic ...
    issues.append(f"YOUR_RULE: {name} — description of issue")
    return issues
```

Then call it from `main()` alongside the other checks.

### Custom Scripts

Place automation scripts in `scripts/`. These are not called by the tools — they are for your own workflows (e.g., batch imports, scheduled compilations, export pipelines).

## License

MIT License. See [LICENSE](LICENSE).

## Acknowledgments

- [Andrej Karpathy](https://karpathy.ai/blog/wiki.html) — the LLM Wiki concept
- [rohitg00/agentmemory](https://github.com/rohitg00/agentmemory) — LLM Wiki v2 patterns and tooling inspiration
