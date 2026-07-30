"""Tests for the non-network :class:`MusicSource` implementations."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from spotify_sync.core.exceptions import SourceError
from spotify_sync.engines.sources.csv_source import CSVSource
from spotify_sync.engines.sources.json_source import JSONSource
from spotify_sync.engines.sources.protocol import dedupe_songs, local_path_from_url


def test_csv_source_reads_song(tmp_path: Path) -> None:
    csv_path = tmp_path / "songs.csv"
    csv_path.write_text(
        "artist,title,album,duration,isrc,spotify_id\n"
        "Muse,Hysteria,Absolution,223,GBAAA0500134,abc123\n",
        encoding="utf-8",
    )
    songs = CSVSource(csv_path).get_songs()
    assert len(songs) == 1
    song = songs[0]
    assert song.artist == "Muse"
    assert song.title == "Hysteria"
    assert song.album == "Absolution"
    assert song.duration == 223
    assert song.isrc == "GBAAA0500134"
    assert song.source_id == "abc123"


def test_csv_source_skips_rows_without_required_columns(tmp_path: Path) -> None:
    csv_path = tmp_path / "songs.csv"
    csv_path.write_text("artist,title\nMuse,Hysteria\n,Oops\nMuse,\n", encoding="utf-8")
    songs = CSVSource(csv_path).get_songs()
    assert len(songs) == 1
    assert songs[0].title == "Hysteria"


def test_csv_source_requires_existence(tmp_path: Path) -> None:
    with pytest.raises(SourceError):
        CSVSource(tmp_path / "missing.csv").get_songs()


def test_csv_source_requires_columns(tmp_path: Path) -> None:
    csv_path = tmp_path / "broken.csv"
    csv_path.write_text("foo,bar\n1,2\n", encoding="utf-8")
    with pytest.raises(SourceError):
        CSVSource(csv_path).get_songs()


def test_csv_source_accepts_case_insensitive_headers(tmp_path: Path) -> None:
    csv_path = tmp_path / "songs.csv"
    csv_path.write_text("ARTIST,Title\nMuse,Hysteria\n", encoding="utf-8")
    songs = CSVSource(csv_path).get_songs()
    assert songs[0].artist == "Muse"


def test_json_source_reads_list(tmp_path: Path) -> None:
    json_path = tmp_path / "songs.json"
    json_path.write_text(
        json.dumps(
            [
                {
                    "artist": "Muse",
                    "title": "Hysteria",
                    "album": "Absolution",
                    "duration": 223,
                    "artists": [{"name": "Muse"}],
                }
            ]
        ),
        encoding="utf-8",
    )
    songs = JSONSource(json_path).get_songs()
    assert len(songs) == 1
    assert songs[0].album == "Absolution"


def test_json_source_reads_spotdl_savefile_shape(tmp_path: Path) -> None:
    json_path = tmp_path / "songs.json"
    json_path.write_text(
        json.dumps({"songs": [{"name": "Hysteria", "artists": [{"name": "Muse"}]}]}),
        encoding="utf-8",
    )
    songs = JSONSource(json_path).get_songs()
    assert songs[0].artist == "Muse"


def test_json_source_handles_invalid_rows(tmp_path: Path) -> None:
    json_path = tmp_path / "songs.json"
    json_path.write_text(json.dumps(["oops", {"artist": "Muse"}, {"artist": "M", "title": "T"}]))
    songs = JSONSource(json_path).get_songs()
    assert len(songs) == 1


def test_json_source_requires_existence(tmp_path: Path) -> None:
    with pytest.raises(SourceError):
        JSONSource(tmp_path / "missing.json").get_songs()


def test_dedupe_songs_counts_correctly() -> None:
    from spotify_sync.core.models import Song

    songs = [
        Song(artist="Muse", title="Hysteria"),
        Song(artist="muse", title="hysteria"),
        Song(artist="Muse", title="Starlight"),
    ]
    unique, dropped = dedupe_songs(songs)
    assert dropped == 1
    assert len(unique) == 2


def test_local_path_from_url_recognises_file_url(tmp_path: Path) -> None:
    target = tmp_path / "x.csv"
    target.touch()
    assert local_path_from_url(f"file://{target}") == target


def test_local_path_from_url_returns_none_for_unknown(tmp_path: Path) -> None:
    assert local_path_from_url("not a url") is None
