"use strict";

const FORMAT_WEIGHT = {
  book: { epub: 100, azw3: 85, mobi: 75, pdf: 65, djvu: 40, txt: 15, cbz: 10, cbr: 10 },
  manga: { cbz: 100, cbr: 95, pdf: 80, epub: 60, djvu: 30, azw3: 30, mobi: 25, txt: 0 },
};
const MIN_TITLE_MATCH = 0.55;
const EXTS = new Set(["epub", "pdf", "cbz", "cbr", "mobi", "azw3", "djvu", "txt"]);

const MIME_TO_FMT = {
  "application/epub+zip": "epub",
  "application/x-mobipocket-ebook": "mobi",
  "application/pdf": "pdf",
  "text/plain; charset=utf-8": "txt",
  "text/plain; charset=us-ascii": "txt",
};

const DRIVE_SCOPE = "https://www.googleapis.com/auth/drive";
const GSI_SRC = "https://accounts.google.com/gsi/client";
const MIME = {
  epub: "application/epub+zip",
  mobi: "application/x-mobipocket-ebook",
  azw3: "application/vnd.amazon.ebook",
  pdf: "application/pdf",
  txt: "text/plain",
  djvu: "image/vnd.djvu",
  cbz: "application/vnd.comicbook+zip",
  cbr: "application/vnd.comicbook-rar",
};

const $ = (sel) => document.querySelector(sel);
const form = $("#search-form");
const kindButtons = [...document.querySelectorAll(".kind")];
const resultsEl = $("#results");
const statusEl = $("#status");
const tpl = $("#result-tpl");

const driveBtn = $("#drive-settings");
const driveModal = $("#drive-modal");
const clientIdInput = $("#client-id");
const folderIdInput = $("#folder-id");

function openDrive() {
  clientIdInput.value = driveState.clientId;
  folderIdInput.value = driveState.folderId;
  driveModal.classList.add("open");
}

driveBtn.addEventListener("click", openDrive);
$("#drive-close").addEventListener("click", () => driveModal.classList.remove("open"));
$("#drive-save").addEventListener("click", () => {
  driveState.clientId = clientIdInput.value.trim();
  driveState.folderId = folderIdInput.value.trim();
  driveModal.classList.remove("open");
});

let kind = "book";
let localFiles = [];

const driveState = {
  get clientId() { return localStorage.getItem("bookagent.clientId") || ""; },
  set clientId(v) { localStorage.setItem("bookagent.clientId", v); },
  get folderId() { return localStorage.getItem("bookagent.folderId") || ""; },
  set folderId(v) { localStorage.setItem("bookagent.folderId", v); },
};

kindButtons.forEach((b) =>
  b.addEventListener("click", () => {
    kind = b.dataset.kind;
    kindButtons.forEach((x) => x.classList.toggle("active", x === b));
  })
);

$("#local-files").addEventListener("change", (e) => {
  localFiles = [...e.target.files];
  $("#local-count").textContent = localFiles.length
    ? `${localFiles.length} local file${localFiles.length > 1 ? "s" : ""} added`
    : "";
});

form.addEventListener("submit", (e) => {
  e.preventDefault();
  run($("#query").value.trim());
});

function setStatus(msg, hidden = false) {
  statusEl.hidden = hidden;
  statusEl.textContent = msg;
}

async function run(query) {
  if (!query && !localFiles.length) return;
  resultsEl.innerHTML = "";
  const btn = $("#search-btn");
  btn.disabled = true;
  setStatus(`Searching ${kind} sources for “${query || "your files"}”…`);
  try {
    const cands = [...(await searchRemote(query, kind)), ...fromLocal(localFiles)];
    const ranked = rank(cands, query, kind);
    btn.disabled = false;
    if (!ranked.length) {
      setStatus("No openly downloadable copy found.");
      return;
    }
    setStatus("", true);
    ranked.forEach((c, i) => resultsEl.appendChild(render(c, i + 1)));
  } catch (err) {
    btn.disabled = false;
    setStatus(`Search failed: ${err.message}`);
  }
}

async function searchRemote(query, kind) {
  if (!query) return [];
  const [gut, ia] = await Promise.allSettled([
    gutenberg(query, kind),
    internetArchive(query, kind),
  ]);
  const out = [];
  if (gut.status === "fulfilled") out.push(...gut.value);
  if (ia.status === "fulfilled") out.push(...ia.value);
  return out;
}

async function gutenberg(query, kind) {
  if (kind !== "book") return [];
  const r = await fetch(`https://gutendex.com/books?search=${encodeURIComponent(query)}`);
  if (!r.ok) throw new Error(`Gutenberg ${r.status}`);
  const data = await r.json();
  const out = [];
  for (const book of (data.results || []).slice(0, 10)) {
    const author = (book.authors || []).map((a) => a.name).join(", ") || "Unknown";
    for (const [mime, url] of Object.entries(book.formats || {})) {
      const fmt = MIME_TO_FMT[mime];
      if (!fmt || url.endsWith(".zip")) continue;
      out.push({
        source: "gutenberg",
        title: book.title,
        author,
        url,
        fmt,
        size: null,
        has_images: url.includes(".images") || url.includes("epub3"),
        downloads: book.download_count || 0,
        file: null,
      });
    }
  }
  return out;
}

async function internetArchive(query, kind) {
  const restricted = "inlibrary OR printdisabled OR lendinglibrary OR internetarchivebooks";
  let q = `title:("${query}") AND mediatype:texts AND NOT collection:(${restricted})`;
  if (kind === "manga") q += " AND (subject:(manga OR comics OR comic) OR collection:(comics))";
  const params = new URLSearchParams({
    q,
    rows: "10",
    "sort[]": "downloads desc",
    output: "json",
    "fl[]": ["identifier", "title", "creator", "downloads"],
  });
  const r = await fetch(`https://archive.org/advancedsearch.php?${params}`);
  if (!r.ok) throw new Error(`Internet Archive ${r.status}`);
  const docs = (await r.json()).response?.docs || [];
  const out = [];
  await Promise.all(
    docs.map(async (doc) => {
      const ident = doc.identifier;
      try {
        const meta = await (await fetch(`https://archive.org/metadata/${ident}`)).json();
        const md = meta.metadata || {};
        if (String(md["access-restricted-item"]).toLowerCase() === "true") return;
        const creator = Array.isArray(doc.creator) ? doc.creator.join(", ") : doc.creator || "Unknown";
        const title = Array.isArray(doc.title) ? doc.title[0] : doc.title || ident;
        for (const f of meta.files || []) {
          const name = f.name || "";
          const ext = name.includes(".") ? name.split(".").pop().toLowerCase() : "";
          if (!EXTS.has(ext) || f.private === "true") continue;
          if (name.endsWith("_text.pdf") || name.endsWith("_bw.pdf") || name.includes("_encrypted")) continue;
          out.push({
            source: "internet_archive",
            title,
            author: creator,
            url: `https://archive.org/download/${ident}/${name.split("/").map(encodeURIComponent).join("/")}`,
            fmt: ext,
            size: f.size ? parseInt(f.size, 10) : null,
            has_images: ["Image Container PDF", "Comic Book ZIP"].includes(f.format) || ["cbz", "cbr"].includes(ext),
            downloads: doc.downloads || 0,
            file: null,
          });
        }
      } catch {
        /* skip items that fail metadata lookup */
      }
    })
  );
  return out;
}

function fromLocal(files) {
  return files.map((file) => {
    const name = file.name;
    const stem = name.includes(".") ? name.slice(0, name.lastIndexOf(".")) : name;
    const ext = name.includes(".") ? name.split(".").pop().toLowerCase() : "";
    const [title, author = ""] = stem.split(" - ");
    return {
      source: "local",
      title: (title || stem).trim(),
      author: author.trim(),
      url: null,
      fmt: ext,
      size: file.size,
      has_images: ["cbz", "cbr"].includes(ext),
      downloads: 0,
      file,
    };
  });
}

function norm(s) {
  return s.toLowerCase().replace(/[^a-z0-9 ]/g, "").trim();
}

function lcs(a, b) {
  const m = a.length, n = b.length;
  const dp = new Uint16Array((m + 1) * (n + 1));
  for (let i = m - 1; i >= 0; i--)
    for (let j = n - 1; j >= 0; j--)
      dp[i * (n + 1) + j] = a[i] === b[j] ? dp[(i + 1) * (n + 1) + j + 1] + 1 : Math.max(dp[(i + 1) * (n + 1) + j], dp[i * (n + 1) + j + 1]);
  return dp[0];
}

function ratio(a, b) {
  if (!a.length || !b.length) return 0;
  return (2 * lcs(a, b)) / (a.length + b.length);
}

function titleMatch(query, title) {
  const q = norm(query), t = norm(title);
  if (!q || !t) return 0;
  if (t.includes(q)) return Math.max(0.9, ratio(q, t));
  return ratio(q, t);
}

function score(c, query, kind) {
  const match = titleMatch(query || c.title, c.title);
  if (match < MIN_TITLE_MATCH) return 0;
  let s = FORMAT_WEIGHT[kind][c.fmt] || 0;
  s += c.has_images ? 15 : 0;
  if (c.size) s += Math.min(20, Math.log10(Math.max(c.size, 1)) * 2.5);
  s += Math.min(10, Math.log10((c.downloads || 0) + 1) * 2);
  return Math.round(s * match * 100) / 100;
}

function rank(cands, query, kind) {
  return cands
    .map((c) => ({ ...c, score: score(c, query, kind) }))
    .filter((c) => c.score > 0)
    .sort((a, b) => b.score - a.score);
}

function filename(c) {
  const safe = `${c.title} - ${c.author}`.replace(/[\\/:*?"<>|]/g, "").trim();
  return `${safe.slice(0, 150)}.${c.fmt}`;
}

function render(c, i) {
  const li = tpl.content.firstElementChild.cloneNode(true);
  li.querySelector(".rank").textContent = i;
  li.querySelector(".title").textContent = c.title;
  li.querySelector(".author").textContent = c.author || "Unknown";
  li.querySelector(".fmt").textContent = c.fmt;
  li.querySelector(".size").textContent = c.size ? `${(c.size / 1e6).toFixed(1)} MB` : "—";
  li.querySelector(".source").textContent = c.source;
  li.querySelector(".score").textContent = `score ${c.score.toFixed(1)}`;
  li.querySelector(".download").addEventListener("click", () => download(c));
  const td = li.querySelector(".to-drive");
  td.addEventListener("click", () => uploadToDrive(c, td));
  return li;
}

async function getBlob(c) {
  return c.file ? c.file : await (await fetch(c.url)).blob();
}

async function download(c) {
  try {
    const blob = await getBlob(c);
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = filename(c);
    a.click();
    URL.revokeObjectURL(a.href);
  } catch {
    if (c.url) window.open(c.url, "_blank");
  }
}

function ensureGis() {
  if (window.google && window.google.accounts) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = GSI_SRC;
    s.onload = resolve;
    s.onerror = () => reject(new Error("could not load Google Identity Services"));
    document.head.appendChild(s);
  });
}

function getToken(clientId) {
  return ensureGis(clientId).then(
    () =>
      new Promise((resolve, reject) => {
        const client = google.accounts.oauth2.initTokenClient({
          client_id: clientId,
          scope: DRIVE_SCOPE,
          callback: (r) => (r.error ? reject(new Error(r.error)) : resolve(r.access_token)),
        });
        client.requestAccessToken();
      })
  );
}

async function createDriveFile(token, name, blob, folderId) {
  const mimeType = MIME[name.split(".").pop().toLowerCase()] || "application/octet-stream";
  const meta = { name, mimeType };
  if (folderId) meta.parents = [folderId];
  const init = await fetch("https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable", {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
      "X-Upload-Content-Type": mimeType,
      "X-Upload-Content-Length": String(blob.size),
    },
    body: JSON.stringify(meta),
  });
  if (!init.ok) throw new Error(`Drive ${init.status}`);
  const location = init.headers.get("Location");
  if (!location) throw new Error("Drive did not return an upload URL");
  const up = await fetch(location, {
    method: "PUT",
    headers: { "Content-Length": String(blob.size) },
    body: blob,
  });
  if (!up.ok) throw new Error(`Drive upload ${up.status}`);
  return up.json();
}

async function uploadToDrive(c, btn) {
  if (!driveState.clientId) {
    openDrive();
    return;
  }
  const prev = btn.textContent;
  btn.disabled = true;
  btn.textContent = "Uploading…";
  try {
    const token = await getToken(driveState.clientId);
    const blob = await getBlob(c);
    const file = await createDriveFile(token, filename(c), blob, driveState.folderId || null);
    btn.disabled = false;
    btn.textContent = "Uploaded";
    window.open(`https://drive.google.com/file/d/${file.id}/view`, "_blank");
  } catch (err) {
    btn.disabled = false;
    btn.textContent = prev;
    setStatus(`Drive upload failed: ${err.message}`);
  }
}
