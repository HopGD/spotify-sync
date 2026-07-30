"""CSV-based :class:`MusicSource`.

The CSV must have a header line. Columns are matched case-insensitively;
recognised names are ``artist``, ``title``, ``album``, ``track_number``,
``disc_number``, ``duration`` (seconds), ``isrc``, ``release_date``,
``cover_url`` and ``spotify_id``.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, ClassVar

from ...core.exceptions import SourceError
from ...core.models import Song
from .protocol import MusicSource

__all__ = ["CSVSource"]


_ALIASES: dict[str, tuple[str, ...]] = {
    "artist": ("artist", "artists", "artist_name"),
    "title": ("title", "track", "track_name", "name"),
    "album": ("album", "album_name"),
    "track_number": ("track_number", "track", "track_no"),
    "disc_number": ("disc_number", "disc", "disc_no"),
    "duration": ("duration", "duration_seconds", "length"),
    "isrc": ("isrc",),
    "release_date": ("release_date", "date", "year"),
    "cover_url": ("cover_url", "cover", "artwork", "image"),
    "spotify_id": ("spotify_id", "spotify_uri"),
}


class CSVSource:
    """A :class:`MusicSource` that reads songs from a CSV file."""

    name = "csv"

    REQUIRED: ClassVar[tuple[str, ...]] = ("artist", "title")

    def __init__(self, path: Path) -> None:
        self._path = path

    def get_songs(self) -> list[Song]:
        if not self._path.exists():
            raise SourceError(f"CSV source not found: {self._path}")
        with self._path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.reader(handle)
            try:
                header = next(reader)
            except StopIteration as error:
                raise SourceError(f"CSV source {self._path} is empty.") from error
            mapping = _build_column_map(header)
            missing = [name for name in self.REQUIRED if mapping.get(name) is None]
            if missing:
                raise SourceError(
                    f"CSV source {self._path} is missing required columns: {', '.join(missing)}."
                )
            return [_row_to_song(row, mapping) for row in reader if row]


def _build_column_map(header: list[str]) -> dict[str, int]:
    normalised = [cell.strip().lower() for cell in header]
    mapping: dict[str, int] = {}
    for canonical, aliases in _ALIASES.items():
        for alias in aliases:
            if alias in normalised:
                mapping[canonical] = normalised.index(alias)
                break
    return mapping


def _row_to_song(row: list[str], mapping: dict[str, int]) -> Song:
    artist = _get(row, mapping, "artist").strip()
    title = _get(row, mapping, "title").strip()
    if not artist or not title:
        raise ValueError("Row without artist or title")

    source_ids: dict[str, str] = {}
    spotify_id = _get(row, mapping, "spotify_id").strip()
    if spotify_id:
        source_ids["spotify"] = spotify_id

    return Song(
        artist=artist,
        title=title,
        album=_get(row, mapping, "album").strip(),
        track_number=_maybe_int(_get(row, mapping, "track_number")),
        disc_number=_maybe_int(_get(row, mapping, "disc_number")),
        duration=_maybe_int(_get(row, mapping, "duration")) or 0,
        isrc=_get(row, mapping, "isrc").strip(),
        release_date=_get(row, mapping, "release_date").strip(),
        cover_url=_get(row, mapping, "cover_url").strip(),
        source_ids=source_ids,
    )


def _get(row: list[str], mapping: dict[str, int], key: str) -> str:
    idx = mapping.get(key)
    if idx is None or idx >= len(row):
        return ""
    return row[idx] or ""


def _maybe_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None
