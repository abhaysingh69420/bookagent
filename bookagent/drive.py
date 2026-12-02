"""Google Drive upload (OAuth desktop flow, resumable uploads)."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

SCOPES = ["https://www.googleapis.com/auth/drive"]
CONFIG_DIR = Path(os.environ.get("BOOKAGENT_CONFIG", Path.home() / ".config" / "bookagent"))


def _service():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    token, secret = CONFIG_DIR / "token.json", CONFIG_DIR / "credentials.json"
    creds = Credentials.from_authorized_user_file(str(token), SCOPES) if token.exists() else None
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not secret.exists():
                raise SystemExit(f"Missing OAuth client file: {secret}\nSee README → 'Google Drive setup'.")
            creds = InstalledAppFlow.from_client_secrets_file(str(secret), SCOPES).run_local_server(port=0)
        token.write_text(creds.to_json())
        token.chmod(0o600)
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def _q(s: str) -> str:
    return s.replace("\\", "\\\\").replace("'", "\\'")


def _find(svc, name: str, parent: str, folder: bool) -> Optional[str]:
    mime = " and mimeType='application/vnd.google-apps.folder'" if folder else ""
    res = svc.files().list(
        q=f"name='{_q(name)}' and '{parent}' in parents and trashed=false{mime}",
        fields="files(id)", supportsAllDrives=True, includeItemsFromAllDrives=True,
    ).execute()
    files = res.get("files", [])
    return files[0]["id"] if files else None


def resolve_folder(svc, folder_id: Optional[str], folder_path: Optional[str]) -> str:
    """Use --folder-id directly, or walk/create --folder-path like 'Library/Manga'."""
    parent = folder_id or "root"
    for part in filter(None, (folder_path or "").split("/")):
        found = _find(svc, part, parent, folder=True)
        if not found:
            found = svc.files().create(
                body={"name": part, "mimeType": "application/vnd.google-apps.folder", "parents": [parent]},
                fields="id", supportsAllDrives=True,
            ).execute()["id"]
        parent = found
    return parent


def upload(path: Path, folder_id: Optional[str] = None, folder_path: Optional[str] = None) -> str:
    from googleapiclient.http import MediaFileUpload

    svc = _service()
    parent = resolve_folder(svc, folder_id, folder_path)
    existing = _find(svc, path.name, parent, folder=False)
    if existing:
        print(f"  already in Drive, skipping upload: {path.name}")
        return existing
    media = MediaFileUpload(str(path), resumable=True, chunksize=8 * 1024 * 1024)
    req = svc.files().create(body={"name": path.name, "parents": [parent]}, media_body=media,
                             fields="id, webViewLink", supportsAllDrives=True)
    resp = None
    while resp is None:
        status, resp = req.next_chunk()
        if status:
            print(f"  uploading… {int(status.progress() * 100)}%", end="\r")
    print(f"  uploaded → {resp.get('webViewLink')}")
    return resp["id"]
