from bookagent.cli import download
from bookagent.sources.base import Candidate
from bookagent.sources.local import LocalFolder


def write(path, content=b"x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def test_finds_matching_files_and_parses_author(tmp_path):
    write(tmp_path / "Dracula - Bram Stoker.epub")
    write(tmp_path / "Frankenstein - Mary Shelley.pdf")
    cands = LocalFolder(tmp_path).search("dracula", "book")
    assert len(cands) == 1
    assert cands[0].title == "Dracula"
    assert cands[0].author == "Bram Stoker"
    assert cands[0].fmt == "epub"
    assert cands[0].size == 1


def test_recurses_into_calibre_style_folders(tmp_path):
    write(tmp_path / "Stoker" / "Dracula (345)" / "Dracula - Bram Stoker.mobi")
    cands = LocalFolder(tmp_path).search("dracula", "book")
    assert len(cands) == 1
    assert cands[0].fmt == "mobi"


def test_manga_kind_finds_cbz_with_images(tmp_path):
    write(tmp_path / "Little Nemo.cbz")
    cands = LocalFolder(tmp_path).search("nemo", "manga")
    assert len(cands) == 1
    assert cands[0].fmt == "cbz"
    assert cands[0].has_images


def test_inert_without_configured_root(monkeypatch, tmp_path):
    monkeypatch.delenv("BOOKAGENT_LOCAL_DIR", raising=False)
    assert LocalFolder().search("anything", "book") == []
    assert LocalFolder(tmp_path / "missing").search("anything", "book") == []


def test_download_copies_local_file(tmp_path):
    src = write(tmp_path / "Dracula - Bram Stoker.epub", b"hello")
    out = tmp_path / "out"
    out.mkdir()
    dest = download(Candidate("local", "Dracula", "Bram Stoker", str(src), "epub"), out)
    assert dest.read_bytes() == b"hello"
    assert dest.name == "Dracula - Bram Stoker.epub"
