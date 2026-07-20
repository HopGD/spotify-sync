"""Playlist export through the spotDL executable, without downloading tracks."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Callable, Sequence

from .exceptions import PlaylistExportError
from .models import Song

RunCommand = Callable[..., subprocess.CompletedProcess[str]]


class SpotdlPlaylistExporter:
    """Export spotDL save files and translate their track data to ``Song`` objects."""

    def __init__(self, runner: RunCommand = subprocess.run, scratch_directory: Path | None = None) -> None:
        self._runner = runner
        self._scratch_directory = scratch_directory

    def songs_for(self, playlist_url: str) -> list[Song]:
        """Export one playlist to a temporary spotDL save file."""
        if self._scratch_directory:
            self._scratch_directory.mkdir(parents=True, exist_ok=True)
        directory = str(self._scratch_directory) if self._scratch_directory else None
        with TemporaryDirectory(prefix="playlist-", dir=directory) as temporary_directory:
            save_file = Path(temporary_directory) / "playlist.spotdl"
            command = ["spotdl", "save", playlist_url, "--save-file", str(save_file)]
            try:
                self._runner(command, capture_output=True, text=True, check=True, encoding="utf-8")
                data = json.loads(save_file.read_text(encoding="utf-8"))
            except FileNotFoundError as error:
                raise PlaylistExportError("spotDL is not installed or is not on PATH.") from error
            except (OSError, json.JSONDecodeError, subprocess.CalledProcessError) as error:
                raise PlaylistExportError(f"Could not export {playlist_url}: {error}") from error
        return _songs_from_save_data(data)


def collect_unique_songs(
    playlist_urls: Sequence[str], exporter: SpotdlPlaylistExporter
) -> tuple[dict[str, int], dict[tuple[str, str], Song]]:
    """Export playlists and return their counts plus tracks keyed by artist/title."""
    counts: dict[str, int] = {}
    unique: dict[tuple[str, str], Song] = {}
    for url in playlist_urls:
        songs = exporter.songs_for(url)
        counts[url] = len(songs)
        for song in songs:
            unique.setdefault(song.key, song)
    return counts, unique


def _songs_from_save_data(data: object) -> list[Song]:
    """Parse supported spotDL save-file layouts defensively."""
    entries = data.get("songs", []) if isinstance(data, dict) else data
    if not isinstance(entries, list):
        raise PlaylistExportError("spotDL returned a save file with no song list.")
    songs: list[Song] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        title = entry.get("name") or entry.get("title")
        artists = entry.get("artists") or entry.get("artist")
        artist = _artist_name(artists)
        if isinstance(title, str) and artist:
            try:
                songs.append(Song(artist, title, spotdl_entry=entry))
            except ValueError:
                continue
    return songs


def _artist_name(value: object) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        names = [item.get("name") if isinstance(item, dict) else item for item in value]
        return ", ".join(name for name in names if isinstance(name, str))
    return ""
