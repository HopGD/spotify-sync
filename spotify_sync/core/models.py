"""Domain models shared across the four engines.

Everything in the project either produces or consumes one of these classes.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final

from ..utils.text import normalize_artist, normalize_title

__all__ = [
    "Song",
    "VideoCandidate",
    "RankedCandidate",
    "DownloadResult",
    "SyncReport",
    "SourceStats",
    "SUPPORTED_FORMATS",
    "AUDIO_EXTENSIONS",
]


SUPPORTED_FORMATS: Final = frozenset({"mp3", "flac", "opus", "m4a", "wav"})
AUDIO_EXTENSIONS: Final = frozenset({".mp3", ".flac", ".m4a", ".opus", ".wav"})


@dataclass(frozen=True, slots=True)
class Song:
    """A track identifier normalised enough to be moved around freely.

    ``Song`` is the *only* object the rest of the program needs to know about;
    sources, search engines, ranking and downloads all speak this language.
    """

    artist: str
    title: str
    album: str = ""
    track_number: int | None = None
    disc_number: int | None = None
    duration: int = 0
    isrc: str = ""
    release_date: str = ""
    cover_url: str = ""
    source_ids: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.artist.strip():
            raise ValueError("A song requires a non-empty artist.")
        if not self.title.strip():
            raise ValueError("A song requires a non-empty title.")
        if self.duration < 0:
            raise ValueError("duration must be >= 0")

    @property
    def key(self) -> tuple[str, str]:
        """Canonical key used to compare two tracks."""
        return normalize_artist(self.artist), normalize_title(self.title)

    @property
    def display(self) -> str:
        return f"{self.artist} - {self.title}"

    @property
    def source_id(self) -> str:
        """Convenience accessor for the most common single-source id."""
        if not self.source_ids:
            return ""
        if "spotify" in self.source_ids:
            return self.source_ids["spotify"]
        return next(iter(self.source_ids.values()))


@dataclass(frozen=True, slots=True)
class VideoCandidate:
    """A YouTube (or other source) video that might match a song."""

    id: str
    title: str
    uploader: str = ""
    duration: int = 0
    view_count: int = 0
    url: str = ""

    def __post_init__(self) -> None:
        if not self.id and not self.url:
            raise ValueError("VideoCandidate requires an id or a url.")
        if self.duration < 0:
            raise ValueError("duration must be >= 0")

    @property
    def watch_url(self) -> str:
        if self.url:
            return self.url
        return f"https://www.youtube.com/watch?v={self.id}"

    @property
    def display(self) -> str:
        suffix = f" ({self.uploader})" if self.uploader else ""
        return f"{self.title}{suffix}"


@dataclass(frozen=True, slots=True)
class RankedCandidate:
    """A :class:`VideoCandidate` plus the score the ranker assigned to it."""

    candidate: VideoCandidate
    score: int
    reasons: tuple[str, ...] = ()

    def __lt__(self, other: "RankedCandidate") -> bool:  # pragma: no cover - trivial
        return self.score < other.score

    def __iter__(self):  # pragma: no cover - trivial, used for tuple unpacking
        yield self.candidate
        yield self.score


@dataclass(frozen=True, slots=True)
class DownloadResult:
    """Outcome of a single song download attempt."""

    song: Song
    candidate: RankedCandidate | None
    success: bool
    output_path: Path | None = None
    message: str = ""


@dataclass(slots=True)
class SourceStats:
    """Counts collected from one :class:`MusicSource`."""

    name: str
    raw_count: int = 0
    unique_count: int = 0
    error: str | None = None


@dataclass(slots=True)
class SyncReport:
    """Aggregate counts from a full :meth:`SyncPipeline.run` invocation."""

    sources: list[SourceStats] = field(default_factory=list)
    total_songs: int = 0
    unique_songs: int = 0
    duplicate_songs: int = 0
    already_in_library: int = 0
    pending: int = 0
    downloaded: int = 0
    failed: int = 0
    skipped_low_score: int = 0
    elapsed_seconds: float = 0.0
