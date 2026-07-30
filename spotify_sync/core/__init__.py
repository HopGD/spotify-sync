"""Core models, exceptions and pipeline glue."""

from __future__ import annotations

from .exceptions import (
    ConfigError,
    DownloadError,
    LibraryError,
    MetadataError,
    SearchError,
    SourceError,
    SpotifySyncError,
)
from .models import (
    AUDIO_EXTENSIONS,
    SUPPORTED_FORMATS,
    DownloadResult,
    RankedCandidate,
    Song,
    SourceStats,
    SyncReport,
    VideoCandidate,
)
from .pipeline import ProgressEvent, ProgressListener, SyncPipeline

__all__ = [
    "AUDIO_EXTENSIONS",
    "SUPPORTED_FORMATS",
    "ConfigError",
    "DownloadError",
    "DownloadResult",
    "LibraryError",
    "MetadataError",
    "ProgressEvent",
    "ProgressListener",
    "RankedCandidate",
    "SearchError",
    "Song",
    "SourceError",
    "SourceStats",
    "SpotifySyncError",
    "SyncPipeline",
    "SyncReport",
    "VideoCandidate",
]
