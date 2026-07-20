"""Typed domain models used by the application."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Final

from .utils import normalize_song_text

SUPPORTED_FORMATS: Final = frozenset({"mp3", "flac", "opus", "m4a", "wav"})


@dataclass(frozen=True, slots=True)
class Song:
    """A track identified by its artist and title."""

    artist: str
    title: str
    spotdl_entry: dict[str, object] | None = field(default=None, compare=False, hash=False, repr=False)

    def __post_init__(self) -> None:
        if not self.artist.strip() or not self.title.strip():
            raise ValueError("A song requires a non-empty artist and title.")

    @property
    def key(self) -> tuple[str, str]:
        """Return the canonical key used to compare tracks."""
        return normalize_song_text(self.artist), normalize_song_text(self.title)

    def __str__(self) -> str:
        return f"{self.artist} - {self.title}"


@dataclass(frozen=True, slots=True)
class AppConfig:
    """Validated runtime configuration."""

    music_directory: Path = Path("./Music")
    download_format: str = "mp3"
    threads: int = 4
    overwrite: bool = False


@dataclass(frozen=True, slots=True)
class DownloadResult:
    """Outcome of a single spotDL download request."""

    song: Song
    success: bool
    message: str = ""


@dataclass(frozen=True, slots=True)
class BatchDownloadResult:
    """Outcome of one spotDL batch process."""

    success: bool
    message: str = ""


@dataclass(frozen=True, slots=True)
class DownloadProgress:
    """A display-oriented update emitted while spotDL processes a batch."""

    song: str
    status: str
    completed: int
    total: int
    percentage: float


@dataclass(slots=True)
class SyncReport:
    """Counts collected during one synchronization run."""

    playlist_song_counts: dict[str, int] = field(default_factory=dict)
    total_songs_from_playlists: int = 0
    unique_songs_from_playlists: int = 0
    duplicate_songs: int = 0
    already_downloaded_count: int = 0
    pending_download_count: int = 0
    successfully_downloaded_count: int = 0
    failed_download_count: int = 0
