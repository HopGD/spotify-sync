"""SearchEngine protocol.

A :class:`SearchEngine` is told about a :class:`Song` and returns a list of
``VideoCandidate``s. It must not rank them and it must not download anything.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ...core.models import Song, VideoCandidate

__all__ = ["SearchEngine"]


@runtime_checkable
class SearchEngine(Protocol):
    """Anything that, given a song, returns candidate videos."""

    name: str

    def search(self, song: Song, *, limit: int = 10) -> list[VideoCandidate]:
        """Return up to *limit* candidates that may match *song*.

        Returning an empty list is valid and means "no match found".
        Implementations must raise :class:`SearchError` only for problems
        that are not "no candidates" (network failure, auth required, …).
        """
        ...
