"""Search engines: turn :class:`Song` into a list of :class:`VideoCandidate`."""

from __future__ import annotations

from .protocol import SearchEngine
from .youtube import YouTubeSearchEngine

__all__ = ["SearchEngine", "YouTubeSearchEngine"]
