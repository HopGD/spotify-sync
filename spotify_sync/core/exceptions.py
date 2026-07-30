"""Domain-specific exceptions for spotify-sync."""

from __future__ import annotations

from pathlib import Path

__all__ = [
    "SpotifySyncError",
    "ConfigError",
    "SourceError",
    "SearchError",
    "DownloadError",
    "MetadataError",
    "LibraryError",
]


class SpotifySyncError(Exception):
    """Base class for expected application failures.

    Any error that is *normal* enough for the user to see (misconfiguration,
    missing credentials, no candidates, …) should subclass this so callers
    can present a clean message instead of a stack trace.
    """


class ConfigError(SpotifySyncError):
    """Raised when the configuration cannot be read or validated."""

    def __init__(self, message: str, *, path: Path | None = None) -> None:
        super().__init__(message)
        self.path = path


class SourceError(SpotifySyncError):
    """Raised when a :class:`MusicSource` cannot return its songs."""


class SearchError(SpotifySyncError):
    """Raised when a search engine cannot run a query."""


class DownloadError(SpotifySyncError):
    """Raised when a download cannot be completed."""

    def __init__(self, message: str, *, url: str | None = None) -> None:
        super().__init__(message)
        self.url = url


class MetadataError(SpotifySyncError):
    """Raised when tags or cover art cannot be written."""


class LibraryError(SpotifySyncError):
    """Raised when the local library cannot be scanned."""
