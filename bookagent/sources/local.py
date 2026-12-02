"""Search a local folder of DRM-free files you own (works with Calibre libraries).

The folder is set by --local-dir or the BOOKAGENT_LOCAL_DIR environment
variable; without one this source is inert and returns nothing.

This file is also the template for writing your own source plugins:

1. Subclass `Source`, set `name` and `kinds` ("book" and/or "manga").
2. Implement `search(query, kind, limit)` to return a list of `Candidate`s
   (one per downloadable file: title, author, url, fmt, size, has_images).
3. Register your class in `bookagent/sources/__init__.py` → `ALL_SOURCES`.

The rest of the tool (parallel search, ranking, download, Drive upload) works
on any source automatically.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import List, Optional

from .base import Candidate, Source

EXTS = {
    "book": {"epub", "azw3", "mobi", "pdf", "djvu", "txt"},
    "manga": {"cbz", "cbr", "pdf", "epub", "djvu"},
}


class LocalFolder(Source):
    name = "local"
    kinds = ("book", "manga")

    def __init__(self, root: Optional[Path] = None):
        env = os.environ.get("BOOKAGENT_LOCAL_DIR", "")
        self.root = Path(root) if root else (Path(env) if env else None)

    def search(self, query: str, kind: str, limit: int = 10) -> List[Candidate]:
        if self.root is None or not self.root.is_dir():
            return []
        tokens = re.findall(r"[a-z0-9]+", query.lower())
        out: List[Candidate] = []
        for f in sorted(self.root.rglob("*")):
            if not f.is_file():
                continue
            ext = f.suffix.lower().lstrip(".")
            if ext not in EXTS[kind]:
                continue
            if tokens and not any(t in f.stem.lower() for t in tokens):
                continue
            title, _, author = f.stem.partition(" - ")
            out.append(
                Candidate(
                    source=self.name,
                    title=title.strip() or f.stem,
                    author=author.strip(),
                    url=str(f),
                    fmt=ext,
                    size=f.stat().st_size,
                    has_images=ext in {"cbz", "cbr"},
                )
            )
            if len(out) >= limit:
                break
        return out
