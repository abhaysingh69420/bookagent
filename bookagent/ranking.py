"""Pick the highest-quality candidate for a query."""
from __future__ import annotations

import math
import re
from difflib import SequenceMatcher
from typing import List

from .sources.base import Candidate

FORMAT_WEIGHT = {
    "book": {"epub": 100, "azw3": 85, "mobi": 75, "pdf": 65, "djvu": 40, "txt": 15, "cbz": 10, "cbr": 10},
    "manga": {"cbz": 100, "cbr": 95, "pdf": 80, "epub": 60, "djvu": 30, "azw3": 30, "mobi": 25, "txt": 0},
}
MIN_TITLE_MATCH = 0.55


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()


def title_match(query: str, title: str) -> float:
    q, t = _norm(query), _norm(title)
    if not q or not t:
        return 0.0
    if q in t:  # "dracula" vs "dracula by bram stoker"
        return max(0.9, SequenceMatcher(None, q, t).ratio())
    return SequenceMatcher(None, q, t).ratio()


def score(c: Candidate, query: str, kind: str) -> float:
    match = title_match(query, c.title)
    if match < MIN_TITLE_MATCH:
        return 0.0
    s = FORMAT_WEIGHT[kind].get(c.fmt, 0)
    s += 15 if c.has_images else 0
    # Bigger file in the same format usually = higher-res scans/images.
    if c.size:
        s += min(20, math.log10(max(c.size, 1)) * 2.5)
    s += min(10, math.log10(c.extra.get("downloads", 0) + 1) * 2)  # popularity as a sanity signal
    return round(s * match, 2)


def rank(cands: List[Candidate], query: str, kind: str) -> List[Candidate]:
    for c in cands:
        c.score = score(c, query, kind)
    return sorted((c for c in cands if c.score > 0), key=lambda c: c.score, reverse=True)
