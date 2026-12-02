# Agent handover: bookagent

_Last updated: 2026-12-02_

## What this is

A Python 3.9+ command-line tool. It takes a book or manga title, searches openly downloadable sources in parallel, ranks every file it finds by quality, downloads the best one and uploads it to a Google Drive folder.

```bash
python -m bookagent "<title>" [--kind book|manga] [--folder-id ID | --folder-path "A/B"] [--dry-run] [--pick N] [--top N] [--keep DIR]
```

## Status

| Area | State |
|---|---|
| Search: Gutenberg (Gutendex API) | ✅ Tested live |
| Search: Internet Archive (open items only) | ✅ Tested live, books and comics |
| Quality ranking | ✅ 3 unit tests pass (`tests/test_ranking.py`) |
| Local source (template + `--local-dir`) | ✅ New, 5 tests pass (`tests/test_local.py`) |
| Download | ✅ Tested end to end ("The Raven", 5.2 MB EPUB) |
| Google Drive upload | ⚠️ Written but **never run**. Blocked on the user's OAuth client file. |
| Web app (GitHub Pages) | ✅ New — static search/rank/download in `web/`, deployed via `.github/workflows/pages.yml` |
| `.venv` | ✅ Recreated this session |
| Git | ❌ Not a git repo yet |

## Code map

- `bookagent/cli.py`: argparse entry point. `gather()` runs every source for the kind in a thread pool, and a failing source is logged and skipped. Then `rank()`, the printed top N, `download()` (streamed), and `drive.upload()`.
- `bookagent/sources/base.py`: `Candidate` dataclass (source, title, author, url, fmt, size, has_images, extra, score; `.filename` is sanitised) and the `Source` base class (`name`, `kinds`, `search(query, kind, limit)`).
- `bookagent/sources/gutenberg.py`: maps MIME types to formats. URLs containing `.images` or `epub3` are flagged `has_images`.
- `bookagent/sources/internet_archive.py`: `advancedsearch` excludes lending collections (`inlibrary`, `printdisabled`, `lendinglibrary`, `internetarchivebooks`). It then calls `/metadata/{id}` per item and skips `access-restricted-item`, private files, `_encrypted` files and `_text.pdf`/`_bw.pdf` derivatives. Manga mode adds a manga/comics subject filter.
- `bookagent/sources/__init__.py`: the `ALL_SOURCES` registry. **Register new sources here.**
- `bookagent/sources/local.py`: `LocalFolder` source — searches a folder (`--local-dir` or `BOOKAGENT_LOCAL_DIR`) of DRM-free files you own, works with Calibre libraries, and doubles as the commented template for writing your own plugins. Inert when no folder is configured. `download()` in `cli.py` copies local paths instead of HTTP.
- `bookagent/ranking.py`: `score = (format weight + 15 if images + min(20, 2.5·log10 size) + min(10, 2·log10 downloads)) × title_match`. A title match below 0.55 drops the candidate. Format weights are per kind (books: epub>azw3>mobi>pdf>djvu>txt; manga: cbz>cbr>pdf>epub).
- `bookagent/drive.py`: OAuth desktop flow with the full `drive` scope (needed to write into folders the app didn't create). Uses `~/.config/bookagent/credentials.json` and `token.json` (chmod 600); `BOOKAGENT_CONFIG` overrides the directory. `resolve_folder()` walks or creates `--folder-path` under `--folder-id` or root. It skips a file if one with the same name already exists in the folder. Uploads are resumable in 8 MB chunks. Shared drives are supported.
- `web/`: static single-page app (no build step) that ports `ranking.py` to JS and calls Gutendex + Internet Archive client-side; downloads via `fetch`→blob with an `open` fallback, and supports local files through a file picker. Drive upload is optional: the user pastes their own Web-app OAuth Client ID (stored in `localStorage`); it uses Google Identity Services `initTokenClient` (full `drive` scope) then a resumable upload to `www.googleapis.com/upload/drive/v3/files`.

## Setup

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest -q tests
.venv/bin/python -W ignore -m bookagent "Pride and Prejudice" --dry-run
```

`-W ignore` hides a harmless urllib3/LibreSSL warning from macOS's system Python.

## Decisions and constraints (don't relitigate)

- **Legal sources only.** The user asked to add LibGen and similar sites. This was **declined**: no LibGen, Anna's Archive, Z-Library or scanlation sites such as MangaDex. Don't add them. New sources must legally offer downloads: public domain, an open licence, or DRM-free files the user owns.
- Internet Archive items are uploaded by users, so some may be copyrighted (one "Little Nemo" result was a 2017 Taschen edition). The README tells the user to check rights. Possible improvement: down-rank or flag items with recent publication dates.

## Next steps (offered to the user, not yet approved)

1. **Verify the Drive upload.** The user creates a Desktop OAuth client, saves it to `~/.config/bookagent/credentials.json`, then runs with `--folder-path`. Steps are in README → "Google Drive setup".
2. **Add legitimate sources**, each as a `Source` subclass registered in `ALL_SOURCES`:
   - Standard Ebooks (high-quality public-domain EPUBs; check its current OPDS/feed access rules)
   - Wikisource and HathiTrust full-view items
   - Comic Book Plus and Digital Comic Museum (public-domain comics as CBZ; DCM may need a login)
3. Smaller ideas: a `git init`; tests for the sources with recorded HTTP fixtures; quieter download progress (it prints with `\r`, which floods non-TTY logs); an optional Claude-based step to resolve ambiguous titles.
