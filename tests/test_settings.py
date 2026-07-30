"""Tests for ``ConfigRepository``."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from spotify_sync.config import ConfigRepository
from spotify_sync.core.exceptions import ConfigError


def test_load_creates_default_file(tmp_path: Path) -> None:
    repo = ConfigRepository.in_directory(tmp_path)
    settings = repo.load()
    assert settings.music_directory == (tmp_path / "Music").resolve()
    assert settings.download_format == "mp3"
    assert settings.workers == 8
    assert settings.max_search_results == 10
    assert settings.minimum_score == 70
    assert (tmp_path / "config.json").exists()


def test_load_validates_unknown_keys(tmp_path: Path) -> None:
    (tmp_path / "config.json").write_text('{"foo": "bar"}')
    with pytest.raises(ConfigError):
        ConfigRepository.in_directory(tmp_path).load()


def test_load_validates_music_directory_is_string(tmp_path: Path) -> None:
    (tmp_path / "config.json").write_text('{"music_directory": 123}')
    with pytest.raises(ConfigError):
        ConfigRepository.in_directory(tmp_path).load()


def test_load_validates_workers_is_positive_int(tmp_path: Path) -> None:
    (tmp_path / "config.json").write_text('{"workers": 0}')
    with pytest.raises(ConfigError):
        ConfigRepository.in_directory(tmp_path).load()
    (tmp_path / "config.json").write_text('{"workers": "fast"}')
    with pytest.raises(ConfigError):
        ConfigRepository.in_directory(tmp_path).load()


def test_load_resolves_relative_music_directory(tmp_path: Path) -> None:
    (tmp_path / "config.json").write_text(json.dumps({"music_directory": "library"}))
    settings = ConfigRepository.in_directory(tmp_path).load()
    assert settings.music_directory == (tmp_path / "library").resolve()


def test_load_accepts_spotify_credentials(tmp_path: Path) -> None:
    (tmp_path / "config.json").write_text(
        json.dumps({"spotify": {"client_id": "abc", "client_secret": "xyz"}})
    )
    settings = ConfigRepository.in_directory(tmp_path).load()
    assert settings.spotify.client_id == "abc"
    assert settings.spotify.client_secret == "xyz"


def test_load_rejects_unknown_spotify_keys(tmp_path: Path) -> None:
    (tmp_path / "config.json").write_text(
        json.dumps({"spotify": {"client_id": "a", "client_secret": "b", "extra": 1}})
    )
    with pytest.raises(ConfigError):
        ConfigRepository.in_directory(tmp_path).load()


def test_playlist_urls_strips_comments_and_blanks(tmp_path: Path) -> None:
    (tmp_path / "playlists.txt").write_text(
        "# header\n"
        "\n"
        "https://open.spotify.com/playlist/abc\n"
        "  # nested comment\n"
        "sources/rock.csv\n"
    )
    urls = ConfigRepository.in_directory(tmp_path).playlist_urls()
    assert urls == [
        "https://open.spotify.com/playlist/abc",
        "sources/rock.csv",
    ]


def test_playlist_urls_creates_default_file_when_missing(tmp_path: Path) -> None:
    urls = ConfigRepository.in_directory(tmp_path).playlist_urls()
    assert urls == []
    assert (tmp_path / "playlists.txt").exists()


def test_save_roundtrip(tmp_path: Path) -> None:
    repo = ConfigRepository.in_directory(tmp_path)
    settings = repo.load()
    settings.music_directory = tmp_path / "Library"
    repo.save(settings)
    again = repo.load()
    assert again.music_directory == (tmp_path / "Library").resolve()
