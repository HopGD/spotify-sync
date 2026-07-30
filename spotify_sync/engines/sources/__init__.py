"""Music sources: pluggable inputs for the pipeline.

A source returns :class:`~spotify_sync.core.models.Song` objects and nothing
else. The rest of the program is unaware of where the songs came from.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from ...config import SpotifySettings
from ...core.exceptions import SourceError
from ...core.models import Song
from .csv_source import CSVSource
from .json_source import JSONSource
from .protocol import MusicSource, dedupe_songs, local_path_from_url
from .spotify import SpotifyClient, SpotifySource

__all__ = [
    "CSVSource",
    "JSONSource",
    "MusicSource",
    "SpotifyClient",
    "SpotifySource",
    "build_source",
    "dedupe_songs",
    "local_path_from_url",
]


def build_source(
    entry: str,
    *,
    spotify_settings: SpotifySettings | None = None,
    project_dir: Path | None = None,
) -> MusicSource:
    """Resolve a ``playlists.txt`` line into a :class:`MusicSource`.

    * Spotify URLs and URIs become :class:`SpotifySource`.
    * ``.csv`` paths become :class:`CSVSource`.
    * ``.json`` paths become :class:`JSONSource`.
    """
    entry = entry.strip()
    if not entry:
        raise SourceError("Empty source entry.")

    if entry.startswith("spotify:") or "spotify.com/playlist/" in entry:
        if spotify_settings is None or not (spotify_settings.client_id and spotify_settings.client_secret):
            raise SourceError(
                "Spotify sources require spotify.client_id and spotify.client_secret in config.json."
            )
        client = SpotifyClient(spotify_settings.client_id, spotify_settings.client_secret)
        return SpotifySource(client, [entry])

    path = Path(entry)
    if not path.is_absolute() and project_dir is not None:
        path = project_dir / path
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return CSVSource(path)
    if suffix == ".json":
        return JSONSource(path)
    raise SourceError(f"Unknown source type for: {entry}")


def collect_all(entries: Iterable[str], **kwargs: object) -> tuple[list[Song], dict[str, int]]:
    """Resolve every entry into a :class:`MusicSource` and dedupe the songs."""
    counts: dict[str, int] = {}
    aggregated: list[Song] = []
    for entry in entries:
        source = build_source(entry, **kwargs)
        songs = source.get_songs()
        counts[source.name + ":" + entry] = len(songs)
        aggregated.extend(songs)
    unique, dropped = dedupe_songs(aggregated)
    return unique, {**counts, "__duplicates__": dropped}
