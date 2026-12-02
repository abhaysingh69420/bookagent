"""bookagent: find the best legal copy of a book/manga and put it in Google Drive."""
from __future__ import annotations

import argparse
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import List, Optional

from .ranking import rank
from .sources import ALL_SOURCES, Candidate, LocalFolder
from .sources.base import http


def gather(query: str, kind: str, sources=None) -> List[Candidate]:
    sources = list(sources if sources is not None else ALL_SOURCES)
    sources = [s for s in sources if kind in s.kinds]

    def run(src):
        try:
            return src.search(query, kind)
        except Exception as e:  # one broken source shouldn't kill the run
            print(f"  [{src.name}] failed: {e}")
            return []

    with ThreadPoolExecutor(max_workers=len(sources) or 1) as ex:
        return [c for res in ex.map(run, sources) for c in res]


def download(c: Candidate, dest_dir: Path) -> Path:
    dest = dest_dir / c.filename
    if not c.url.startswith(("http://", "https://")):
        src = Path(c.url)
        shutil.copy2(src, dest)
        print(f"  copied {dest.name} ({src.stat().st_size / 1e6:.1f} MB)")
        return dest
    with http().get(c.url, stream=True, timeout=60) as r:
        r.raise_for_status()
        total = int(r.headers.get("content-length", 0))
        done = 0
        with open(dest, "wb") as f:
            for chunk in r.iter_content(1 << 16):
                f.write(chunk)
                done += len(chunk)
                if total:
                    print(f"  downloading… {done * 100 // total}%", end="\r")
    print(f"  downloaded {dest.name} ({done / 1e6:.1f} MB)        ")
    return dest


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(prog="bookagent", description=__doc__)
    p.add_argument("title", help="Book or manga title")
    p.add_argument("--kind", choices=["book", "manga"], default="book")
    p.add_argument("--folder-id", help="Google Drive folder ID to upload into")
    p.add_argument("--folder-path", help="Drive folder path, created if missing (e.g. 'Library/Books')")
    p.add_argument("--top", type=int, default=5, help="How many ranked results to show")
    p.add_argument("--pick", type=int, help="Upload result #N instead of the best one")
    p.add_argument("--local-dir", type=Path,
                   help="Also search this folder for DRM-free files you own (e.g. a Calibre library)")
    p.add_argument("--dry-run", action="store_true", help="Search and rank only; no download/upload")
    p.add_argument("--keep", type=Path, help="Also keep the downloaded file in this local folder")
    a = p.parse_args(argv)

    print(f"Searching {a.kind} sources for “{a.title}”…")
    sources = ALL_SOURCES
    if a.local_dir:
        sources = [s for s in ALL_SOURCES if not isinstance(s, LocalFolder)] + [LocalFolder(a.local_dir)]
    ranked = rank(gather(a.title, a.kind, sources), a.title, a.kind)
    if not ranked:
        print("No openly downloadable copy found. (Only public-domain / open sources are searched.)")
        return 1
    for i, c in enumerate(ranked[: a.top], 1):
        size = f"{c.size / 1e6:.1f}MB" if c.size else "?"
        print(f"  {i}. [{c.score:6.1f}] {c.fmt:5} {size:>8}  {c.title} — {c.author}  ({c.source})")
    if a.dry_run:
        return 0

    choice = ranked[(a.pick or 1) - 1]
    print(f"\nSelected: {choice.title} [{choice.fmt}] from {choice.source}")
    with tempfile.TemporaryDirectory() as tmp:
        dest_dir = a.keep or Path(tmp)
        dest_dir.mkdir(parents=True, exist_ok=True)
        path = download(choice, dest_dir)
        if a.folder_id or a.folder_path:
            from .drive import upload

            upload(path, a.folder_id, a.folder_path)
        else:
            print("  no --folder-id/--folder-path given; skipped Drive upload")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
