#!/usr/bin/env python3
"""List raw files that haven't been compiled into the wiki yet.

Usage:
    python tools/compile.py          # show uncompiled files
    python tools/compile.py --all    # show all raw files with status
"""

import argparse
from pathlib import Path

WIKI_DIR = Path(__file__).parent.parent / "wiki"
RAW_DIR = Path(__file__).parent.parent / "raw"


def get_status() -> list[tuple[str, bool]]:
    sources_dir = WIKI_DIR / "sources"
    compiled_stems = {p.stem for p in sources_dir.glob("*.md")} if sources_dir.exists() else set()

    files = []
    if RAW_DIR.exists():
        for f in sorted(RAW_DIR.iterdir()):
            if f.name.startswith("."):
                continue
            files.append((f.name, f.stem in compiled_stems))
    return files


def main():
    parser = argparse.ArgumentParser(description="Check compilation status of raw files")
    parser.add_argument("--all", action="store_true", help="Show all files, not just uncompiled")
    args = parser.parse_args()

    files = get_status()
    if not files:
        print("No files in raw/. Add source documents to get started.")
        return

    uncompiled = [(name, status) for name, status in files if not status]

    if args.all:
        for name, compiled in files:
            mark = "OK" if compiled else "PENDING"
            print(f"  [{mark:>7}] {name}")
    else:
        if uncompiled:
            print(f"{len(uncompiled)} file(s) pending compilation:\n")
            for name, _ in uncompiled:
                print(f"  - {name}")
            print(f"\nAsk the LLM: \"Compile new sources from raw/ into the wiki\"")
        else:
            print(f"All {len(files)} file(s) compiled.")


if __name__ == "__main__":
    main()
