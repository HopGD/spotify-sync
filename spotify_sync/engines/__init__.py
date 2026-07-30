"""The four independent engines of spotify-sync."""

from __future__ import annotations

from . import download, ranking, search, sources

__all__ = ["download", "ranking", "search", "sources"]
