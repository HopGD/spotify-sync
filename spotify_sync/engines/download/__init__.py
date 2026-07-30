"""Download engines: turn a chosen :class:`VideoCandidate` into an audio file."""

from __future__ import annotations

from .protocol import DownloadEngine
from .ytdlp import YtDlpDownloadEngine

__all__ = ["DownloadEngine", "YtDlpDownloadEngine"]
