"""Focused tests for state-free core behavior."""

import json
from pathlib import Path

from spotify_sync.config import ConfigRepository
from spotify_sync.downloader import SpotdlDownloader, _progress_from_line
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

    class Process:
        stdout = iter(["Artist - Song: Downloading\n", "1/1 complete\n"])

        def wait(self) -> int:
            return 0

    def process_factory(command: list[str], **_kwargs: object) -> Process:
        commands.append(command)
        batch_path = Path(command[2])
        assert json.loads(batch_path.read_text()) == [{"name": "Song", "artists": [{"name": "Artist"}]}]
        return Process()

    song = Song("Artist", "Song", {"name": "Song", "artists": [{"name": "Artist"}]})
    result = SpotdlDownloader(process_factory, tmp_path).download([song], AppConfig(tmp_path / "Music"))
    assert result.success
    assert len(commands) == 1
    assert commands[0][:2] == ["spotdl", "download"]
    assert "--simple-tui" in commands[0]


def test_spotdl_simple_tui_lines_become_global_progress_updates() -> None:
    update = _progress_from_line("Artist - Song: Downloading", 2, 0, 0)
    assert update is not None
    completed, percentage, event = update
    assert (completed, percentage) == (0, 35)
    assert event.song == "Artist - Song"
    assert event.status == "Downloading"

    update = _progress_from_line("1/2 complete", 2, completed, percentage)
    assert update is not None
    completed, percentage, event = update
    assert (completed, percentage, event.status) == (1, 50, "Completed")
