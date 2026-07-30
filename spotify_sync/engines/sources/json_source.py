"""JSON-based :class:`MusicSource`.

Accepts either:

* a top-level list of song objects, or
* ``{"songs": [...]}`` (spotDL-style save files).

Each entry must contain ``artist`` and ``title``; everything else is optional
but encouraged.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ...core.exceptions import SourceError
from ...core.models import Song
from .protocol import MusicSource

__all__ = ["JSONSource"]


class JSONSource:
    """A :class:`MusicSource` that reads songs from a JSON file."""

    name = "json"

    def __init__(self, path: Path) -> None:
        self._path = path

    def get_songs(self) -> list[Song]:
        if not self._path.exists():
            raise SourceError(f"JSON source not found: {self._path}")
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise SourceError(f"Cannot read JSON source {self._path}: {error}") from error
        entries = _extract_entries(data)
        if not isinstance(entries, list):
            raise SourceError(f"JSON source {self._path} did not contain a song list.")
        songs: list[Song] = []
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            try:
                songs.append(_entry_to_song(entry))
            except ValueError:
                continue
        return songs


def _extract_entries(data: Any) -> Any:
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return data.get("songs", data.get("tracks"))
    return None


def _entry_to_song(entry: dict[str, Any]) -> Song:
    artist = _artist(entry)
    title = _str(entry, "title", *("name", "track"))
    if not artist or not title:
        raise ValueError("Entry without artist or title")

    source_ids: dict[str, str] = {}
    spotify_id = _str(entry, "spotify_id", "spotify_uri")
    if spotify_id:
        source_ids["spotify"] = spotify_id

    return Song(
        artist=artist,
        title=title,
        album=_str(entry, "album"),
        track_number=_maybe_int(entry.get("track_number")),
        disc_number=_maybe_int(entry.get("disc_number")),
        duration=_maybe_int(entry.get("duration")) or 0,
        isrc=_str(entry, "isrc"),
        release_date=_str(entry, "release_date", "date"),
        cover_url=_str(entry, "cover_url", "cover", "image"),
        source_ids=source_ids,
    )


def _artist(entry: dict[str, Any]) -> str:
    raw = entry.get("artist") or entry.get("artists")
    if isinstance(raw, str):
        return raw.strip()
    if isinstance(raw, list) and raw:
        first = raw[0]
        if isinstance(first, dict):
            return str(first.get("name", "")).strip()
        return str(first).strip()
    return ""


def _str(entry: dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = entry.get(key)
        if isinstance(value, str):
            return value.strip()
    return ""


def _maybe_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None
