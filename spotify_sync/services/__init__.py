"""Application services — scanning, dedup, cover art."""

from __future__ import annotations

from .cover import CoverService
from .dedup import missing_songs, unique_songs
from .library import LibraryIndex, LibraryScanner

__all__ = [
    "CoverService",
    "LibraryIndex",
    "LibraryScanner",
    "missing_songs",
    "unique_songs",
]
