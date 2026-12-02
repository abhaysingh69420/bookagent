# bookagent

Give it a book or manga/comic title. It searches several sources at once, ranks every file it finds by quality, downloads the best one, and uploads it to a Google Drive folder.

## Web app

A static version runs entirely in the browser and is deployed to GitHub Pages. It searches the same sources, ranks identically, and downloads files directly — no server, no keys. It also supports adding your own local files (nothing leaves your browser).

- Live: `https://<your-user>.github.io/<repo>/`
- Source: `web/` (plain HTML/CSS/JS, no build step)
- Deploy: push to `main` (workflow in `.github/workflows/pages.yml`), or enable Pages → "Deploy from a branch" → `/web` in repo Settings.

### Web app: Google Drive upload (optional)

The web app can upload straight into a Drive folder. It uses your own OAuth Client ID — no secret is shipped.

1. Google Cloud Console → create a project → enable the **Drive API**.
2. **Credentials → Create credentials → OAuth client ID → Web application**.
3. Add an **Authorized JavaScript origin** = your Pages URL (e.g. `https://<user>.github.io`).
4. Because the app uses a restricted scope, set the consent screen to **Testing** and add your email as a test user.
5. In the app, click **Drive**, paste the Client ID (and an optional folder ID), then hit **To Drive** on any result.

The Client ID and folder ID are stored in your browser's `localStorage` only.

```bash
python -m bookagent "Pride and Prejudice" --folder-path "Library/Books"
python -m bookagent "Little Nemo" --kind manga --folder-id 1AbC...xyz
python -m bookagent "Dracula" --dry-run           # just show the ranked results
python -m bookagent "Dracula" --pick 3 --folder-path Library/Books   # upload result #3 instead
python -m bookagent "Dracula" --local-dir ~/Books  # also search your own DRM-free files
```

## Sources

| Source | What it has |
|---|---|
| Project Gutenberg (Gutendex API) | 75k+ public-domain books, with illustrated EPUBs |
| Internet Archive | Openly downloadable books and comics. Lending-library and access-restricted items are skipped. |
| Local folder (`--local-dir` / `BOOKAGENT_LOCAL_DIR`) | Your own DRM-free files, incl. Calibre libraries. Also the commented template for writing your own source plugins. |

Only sources that let anyone download the file legally are included. Shadow libraries and scanlation sites aren't. Internet Archive items are uploaded by users, so check the rights on anything recent before you keep it. To add a source (for example a store where you buy DRM-free books), subclass `Source` in `bookagent/sources/` and register it in `ALL_SOURCES`. `bookagent/sources/local.py` is a minimal, commented example you can copy.

## How it ranks quality

`score = (format weight + illustrations bonus + file-size bonus + popularity) × title match`

- **Books:** EPUB > AZW3 > MOBI > PDF > DjVu > TXT
- **Manga/comics:** CBZ > CBR > PDF > EPUB. Within the same format, a bigger file usually means higher-resolution scans.
- Results with a title match below 0.55 are dropped.

## Google Drive setup (once)

1. In Google Cloud Console, create a project and enable the **Google Drive API**.
2. Go to **APIs & Services → Credentials → Create credentials → OAuth client ID → Desktop app**. Download the JSON file.
3. Save it as `~/.config/bookagent/credentials.json`.
4. The first upload opens a browser for consent. The token is then cached in `~/.config/bookagent/token.json`.

`--folder-id` is the ID in the folder's URL (`drive.google.com/drive/folders/<ID>`). `--folder-path` walks a path from My Drive (or from `--folder-id`) and creates any folders that are missing. A file that's already in the folder with the same name is skipped.

## Install

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest -q tests
```
