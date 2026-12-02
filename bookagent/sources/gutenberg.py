"""Project Gutenberg via the Gutendex API (public-domain books)."""
from __future__ import annotations

from typing import List

from .base import Candidate, Source, http

MIME_TO_FMT = {
    "application/epub+zip": "epub",
    "application/x-mobipocket-ebook": "mobi",
    "application/pdf": "pdf",
    "text/plain; charset=utf-8": "txt",
    "text/plain; charset=us-ascii": "txt",
}


class Gutenberg(Source):
    name = "gutenberg"
    kinds = ("book",)

    def search(self, query: str, kind: str, limit: int = 10) -> List[Candidate]:
        r = http().get("https://gutendex.com/books", params={"search": query}, timeout=30)
        r.raise_for_status()
        out: List[Candidate] = []
        for book in r.json().get("results", [])[:limit]:
            author = ", ".join(a["name"] for a in book.get("authors", [])) or "Unknown"
            for mime, url in book.get("formats", {}).items():
                fmt = MIME_TO_FMT.get(mime)
                if not fmt or url.endswith(".zip"):
                    continue
                out.append(
                    Candidate(
                        source=self.name,
                        title=book["title"],
                        author=author,
                        url=url,
                        fmt=fmt,
                        # Gutenberg's ".images" files keep illustrations: the better copy.
                        has_images=".images" in url or "epub3" in url,
                        extra={"downloads": book.get("download_count", 0)},
                    )
                )
        return out
