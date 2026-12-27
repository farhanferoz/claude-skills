"""Finds pages in a shared workspace that are short copies of a GitHub note: notion_copies.py FOLDER, a folder of fetched pages, one JSON file a page.

A copy says "Full note ... issues/N" at its end. Every page is listed as copy or not; ends with an error if there is a copy, because the note is the only home of its result."""
import json
import re
import sys
from pathlib import Path

COPY = re.compile(r"Full note[^\n]*?/issues/(\d+)")


def copies(folder: Path) -> tuple[int, list[tuple[str, str]]]:
    """How many pages were read, and the title and the issue of every copy among them."""
    pages = [p for p in (json.loads(f.read_text()) for f in sorted(folder.glob("*.json"))) if "title" in p and "text" in p]
    return len(pages), [(p["title"], m[1]) for p in pages if (m := COPY.search(p["text"]))]


if __name__ == "__main__":
    read, found = copies(Path(sys.argv[1]))
    print(f"{read} pages read, {len(found)} copies")
    for title, issue in found:
        print(f"  {title}: a copy of issue {issue}. Put a link to the issue in its place, then ask for its removal")
    raise SystemExit(bool(found) or not read)
