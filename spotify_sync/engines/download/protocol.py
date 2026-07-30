"""DownloadEngine protocol.

A :class:`DownloadEngine` only knows how to fetch a single
:class:`VideoCandidate` and turn it into an audio file on disk. It must not
know about :class:`Song` objects, playlists or rankings.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from ...core.models import VideoCandidate

__all__ = ["DownloadEngine"]


@runtime_checkable
class DownloadEngine(Protocol):
    """Anything that can download a chosen candidate to disk."""

    name: str

    def download(
        self,
        candidate: VideoCandidate,
        output_template: str,
        output_directory: Path,
        *,
        overwrite: bool = False,
        on_progress: "object | None" = None,
    ) -> Path:
        """Download *candidate* into *output_directory* and return its path.

        ``output_template`` is passed to ``yt-dlp`` (e.g.
        ``"{artist} - {title}.{ext}"``). Implementations must respect
        ``overwrite`` and never leave half-written files.
        """
        ...
