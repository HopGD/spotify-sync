"""Deduplication helpers shared by the pipeline and the tests."""

from __future__ import annotations

from collections.abc import Iterable

from ..core.models import Song

__all__ = ["unique_songs", "missing_songs"]


def unique_songs(songs: Iterable[Song]) -> tuple[list[Song], int]:
    """Return ``(unique, duplicates)`` keyed on :attr:`Song.key`."""
    seen: dict[tuple[str, str], Song] = {}
    total = 0
    for song in songs:
        total += 1
        seen.setdefault(song.key, song)
    return list(seen.values()), total - len(seen)


def missing_songs(songs: Iterable[Song], library_keys: set[tuple[str, str]]) -> list[Song]:
    """Return songs whose key is *not* present in ``library_keys``."""
    return [song for song in songs if song.key not in library_keys]
