"""Focused tests for state-free core behavior."""

import json
from pathlib import Path
from subprocess import CompletedProcess

from spotify_sync.config import ConfigRepository
from spotify_sync.downloader import SpotdlDownloader
from spotify_sync.models import AppConfig, Song
from spotify_sync.playlist import _songs_from_save_data
from spotify_sync.scanner import scan_local_music


def test_config_resolves_music_directory_relative_to_config(tmp_path: Path) -> None:
    (tmp_path / "config.json").write_text(json.dumps({"music_directory": "library", "threads": 2, "download_format": "flac", "overwrite": False}))
    config = ConfigRepository.in_directory(tmp_path).load()
    assert config.music_directory == tmp_path / "library"


def test_playlist_parser_and_song_comparison_normalize_text() -> None:
    songs = _songs_from_save_data([{"name": "  Hysteria ", "artists": [{"name": "MUSE"}]}])
    assert songs == [Song("MUSE", "  Hysteria ")]
    assert songs[0].key == Song("muse", "Hysteria").key


def test_scanner_uses_filename_when_tags_are_missing(tmp_path: Path) -> None:
    track = tmp_path / "Muse - Hysteria.mp3"
    track.write_bytes(b"not audio")
    assert Song("Muse", "Hysteria").key in scan_local_music(tmp_path)


def test_downloader_invokes_spotdl_once_with_a_save_file(tmp_path: Path) -> None:
    commands: list[list[str]] = []

    def runner(command: list[str], **_kwargs: object) -> CompletedProcess[str]:
        commands.append(command)
        batch_path = Path(command[2])
        assert json.loads(batch_path.read_text()) == [{"name": "Song", "artists": [{"name": "Artist"}]}]
        return CompletedProcess(command, 0, "", "")

    song = Song("Artist", "Song", {"name": "Song", "artists": [{"name": "Artist"}]})
    result = SpotdlDownloader(runner, tmp_path).download([song], AppConfig(tmp_path / "Music"))
    assert result.success
    assert len(commands) == 1
    assert commands[0][:2] == ["spotdl", "download"]
