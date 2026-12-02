"""Internet Archive — openly downloadable items only.

Lending-library / print-disabled / access-restricted items are skipped, so only
public-domain and openly licensed files are returned.
"""
from __future__ import annotations

from typing import List

from .base import Candidate, Source, http

EXTS = {"epub", "pdf", "cbz", "cbr", "mobi", "azw3", "djvu", "txt"}
RESTRICTED = "inlibrary OR printdisabled OR lendinglibrary OR internetarchivebooks"


class InternetArchive(Source):
    name = "internet_archive"
    kinds = ("book", "manga")

    def search(self, query: str, kind: str, limit: int = 10) -> List[Candidate]:
        s = http()
        q = f'title:("{query}") AND mediatype:texts AND NOT collection:({RESTRICTED})'
        if kind == "manga":
            q += " AND (subject:(manga OR comics OR comic) OR collection:(comics))"
        r = s.get(
            "https://archive.org/advancedsearch.php",
            params={"q": q, "fl[]": ["identifier", "title", "creator", "downloads"],
                    "rows": limit, "sort[]": "downloads desc", "output": "json"},
            timeout=30,
        )
        r.raise_for_status()
        out: List[Candidate] = []
        for doc in r.json().get("response", {}).get("docs", []):
            ident = doc["identifier"]
            meta = s.get(f"https://archive.org/metadata/{ident}", timeout=30).json()
            md = meta.get("metadata", {})
            if str(md.get("access-restricted-item", "")).lower() == "true":
                continue
            creator = doc.get("creator") or "Unknown"
            if isinstance(creator, list):
                creator = ", ".join(creator)
            title = doc.get("title") or ident
            if isinstance(title, list):
                title = title[0]
            for f in meta.get("files", []):
                name = f.get("name", "")
                ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
                if ext not in EXTS or f.get("private") == "true":
                    continue
                if name.endswith(("_text.pdf", "_bw.pdf")) or "_encrypted" in name:
                    continue  # low-quality derivatives / DRM'd lending copies
                out.append(
                    Candidate(
                        source=self.name,
                        title=title,
                        author=creator,
                        url=f"https://archive.org/download/{ident}/{requests_quote(name)}",
                        fmt=ext,
                        size=int(f["size"]) if f.get("size") else None,
                        has_images=f.get("format", "") in {"Image Container PDF", "Comic Book ZIP"}
                        or ext in {"cbz", "cbr"},
                        extra={"downloads": doc.get("downloads", 0), "ia_format": f.get("format")},
                    )
                )
        return out


def requests_quote(name: str) -> str:
    from urllib.parse import quote

    return quote(name)
