from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

import requests

USER_AGENT = "bookagent/0.1 (+https://github.com/; personal library tool)"


def http() -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    return s


@dataclass
class Candidate:
    """One downloadable file found by a source."""

    source: str
    title: str
    author: str
    url: str
    fmt: str  # lowercase extension: epub, pdf, cbz, ...
    size: Optional[int] = None  # bytes, if known
    has_images: bool = False
    extra: dict = field(default_factory=dict)
    score: float = 0.0

    @property
    def filename(self) -> str:
        safe = "".join(c for c in f"{self.title} - {self.author}" if c not in '\\/:*?"<>|').strip()
        return f"{safe[:150]}.{self.fmt}"


class Source:
    name = "base"
    #: kinds this source is useful for: "book", "manga"
    kinds = ("book",)

    def search(self, query: str, kind: str, limit: int = 10) -> List[Candidate]:
        raise NotImplementedError
