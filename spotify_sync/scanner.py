"""Build an index of the local library; the filesystem is the source of truth."""

from __future__ import annotations

from pathlib import Path

from mutagen import File as mutagen_file

from .models import Song

AUDIO_EXTENSIONS = frozenset({".mp3", ".flac", ".m4a", ".opus", ".wav"})


def scan_local_music(music_directory: Path) -> set[tuple[str, str]]:
    """Return normalized keys from audio metadata, with filename fallback."""
    if not music_directory.is_dir():
        return set()
    songs: set[tuple[str, str]] = set()
    for path in music_directory.rglob("*"):
        if not path.is_file() or path.suffix.casefold() not in AUDIO_EXTENSIONS:
            continue
        song = _song_from_metadata(path) or _song_from_filename(path)
        if song:
            songs.add(song.key)
    return songs


def _song_from_metadata(path: Path) -> Song | None:
    try:
        audio = mutagen_file(path, easy=True)
        artist = audio.get("artist", [""])[0] if audio else ""
        title = audio.get("title", [""])[0] if audio else ""
        return Song(str(artist), str(title)) if artist and title else None
    except Exception:  # Invalid or unsupported media must not break a sync.
        return None


def _song_from_filename(path: Path) -> Song | None:
    artist, separator, title = path.stem.partition(" - ")
    if not separator:
        return None
    try:
        return Song(artist.strip(), title.strip())
    except ValueError:
        return None
