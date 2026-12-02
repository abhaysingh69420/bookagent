from .base import Candidate, Source
from .gutenberg import Gutenberg
from .internet_archive import InternetArchive
from .local import LocalFolder

# Add new Source subclasses here. Only use sources that legally offer the file
# for download (public domain, open licence, or DRM-free files you bought).
ALL_SOURCES = [Gutenberg(), InternetArchive(), LocalFolder()]

__all__ = ["Candidate", "Source", "ALL_SOURCES", "LocalFolder"]
