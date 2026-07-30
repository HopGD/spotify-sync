"""MusicSource protocol and helpers.

A :class:`MusicSource` returns :class:`~spotify_sync.core.models.Song` objects
and nothing else. The rest of the program never has to know whether the songs
came from Spotify, a CSV file or a hand-written JSON dump.

Implementations are deliberately small and self-contained.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Protocol, runtime_checkable

from ...core.models import Song

__all__ = ["MusicSource"]


@runtime_checkable
class MusicSource(Protocol):
    """Anything that can list songs.

    The protocol is :func:`typing.runtime_checkable` so test code can assert
    ``isinstance(obj, MusicSource)`` without subclassing.
    """

    name: str

    def get_songs(self) -> list[Song]:
        """Return all songs this source knows about.

        The returned list must contain at least ``artist`` and ``title``; the
        rest of the fields are optional but encouraged. Sources are free to
        call out to the network, read a file or just return a hardcoded list.
        """
        ...


def dedupe_songs(songs: Iterable[Song]) -> tuple[list[Song], int]:
    """Return the unique songs (by :attr:`Song.key`) and how many were dropped."""
    seen: dict[tuple[str, str], Song] = {}
    total = 0
    for song in songs:
        total += 1
        seen.setdefault(song.key, song)
    return list(seen.values()), total - len(seen)


def local_path_from_url(value: str) -> Path | None:
    """Return a local path if *value* looks like a file the user wants to load.

    Recognises ``file://`` URLs and bare paths that exist on disk.
    """
    if value.startswith("file://"):
        return Path(value[len("file://") :])
    path = Path(value)
    if path.exists():
        return path
    return None
