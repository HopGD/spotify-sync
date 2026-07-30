"""LibraryScanner — index the local music directory.

The filesystem is the source of truth. If a file is missing from the index,
the pipeline will try to download it again on the next run.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Final

from ..core.exceptions import LibraryError
from ..core.models import AUDIO_EXTENSIONS, Song

__all__ = ["LibraryIndex", "LibraryScanner", "MetadataReader"]

MetadataReader = Callable[[Path], Song | None]


@dataclass(frozen=True, slots=True)
class LibraryIndex:
    """What we know about the local music folder."""

    songs: tuple[Song, ...]
    paths: tuple[Path, ...]

    @property
    def keys(self) -> set[tuple[str, str]]:
        return {song.key for song in self.songs}

    def __len__(self) -> int:
        return len(self.songs)


def _try_import_mutagen():
    try:
        from mutagen import File as mutagen_file

        return mutagen_file
    except ImportError:
        return None


def _build_default_reader() -> MetadataReader:
    mutagen_file = _try_import_mutagen()

    def reader(path: Path) -> Song | None:
        song = _read_with_mutagen(path, mutagen_file) if mutagen_file else None
        return song or _song_from_filename(path)

    return reader


class LibraryScanner:
    """Scan ``music_directory`` and return an index of the songs it finds."""

    AUDIO_EXTENSIONS: Final = AUDIO_EXTENSIONS

    def __init__(
        self,
        music_directory: Path,
        *,
        metadata_reader: MetadataReader | None = None,
    ) -> None:
        self._music_directory = music_directory
        self._metadata_reader = metadata_reader or _build_default_reader()

    def scan(self) -> LibraryIndex:
        """Read every audio file in the directory and collect what we can."""
        if not self._music_directory.exists():
            return LibraryIndex(songs=(), paths=())
        if not self._music_directory.is_dir():
            raise LibraryError(f"Music path is not a directory: {self._music_directory}")
        songs: list[Song] = []
        paths: list[Path] = []
        for path in self._iter_audio_files():
            try:
                song = self._metadata_reader(path)
            except (OSError, ValueError):
                continue
            if song is not None:
                songs.append(song)
                paths.append(path)
        return LibraryIndex(tuple(songs), tuple(paths))

    def _iter_audio_files(self):
        for path in self._music_directory.rglob("*"):
            if not path.is_file():
                continue
            if path.suffix.casefold() not in self.AUDIO_EXTENSIONS:
                continue
            yield path


def _read_with_mutagen(path: Path, mutagen_file) -> Song | None:
    if mutagen_file is None:
        return None
    try:
        audio = mutagen_file(path, easy=True)
    except Exception:
        return None
    if audio is None:
        return None
    tags = getattr(audio, "tags", None) or {}
    if not tags:
        return None
    artist = _first_tag(tags.get("artist"))
    title = _first_tag(tags.get("title"))
    if not artist or not title:
        return None
    album = _first_tag(tags.get("album")) or ""
    track_number = _maybe_int(_first_tag(tags.get("tracknumber")))
    disc_number = _maybe_int(_first_tag(tags.get("discnumber")))
    try:
        return Song(
            artist=str(artist),
            title=str(title),
            album=str(album),
            track_number=track_number,
            disc_number=disc_number,
            duration=int(audio.info.length) if audio.info and audio.info.length else 0,
        )
    except ValueError:
        return None


def _song_from_filename(path: Path) -> Song | None:
    artist, separator, title = path.stem.partition(" - ")
    if not separator:
        return None
    artist = artist.strip()
    title = title.strip()
    if not artist or not title:
        return None
    try:
        return Song(artist=artist, title=title)
    except ValueError:
        return None


def _first_tag(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (list, tuple)) and value:
        first = value[0]
        if isinstance(first, str):
            return first.strip()
    return ""


def _maybe_int(value: object) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        head = value.split("/", 1)[0].strip()
        if head.isdigit():
            return int(head)
    return None
