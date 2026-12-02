from bookagent.ranking import rank, title_match
from bookagent.sources.base import Candidate


def c(fmt, title="Dracula", size=None, images=False):
    return Candidate("t", title, "Stoker", "http://x", fmt, size=size, has_images=images)


def test_book_prefers_epub_with_images():
    best = rank([c("pdf"), c("txt"), c("epub"), c("epub", images=True)], "Dracula", "book")
    assert best[0].fmt == "epub" and best[0].has_images


def test_manga_prefers_cbz_and_bigger_scans():
    best = rank([c("epub"), c("cbz", size=50_000_000), c("cbz", size=5_000_000)], "Dracula", "manga")
    assert best[0].fmt == "cbz" and best[0].size == 50_000_000


def test_wrong_titles_are_dropped():
    assert rank([c("epub", title="Frankenstein")], "Dracula", "book") == []
    assert title_match("dracula", "Dracula's Guest") > 0.55
