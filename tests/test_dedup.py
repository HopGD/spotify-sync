"""Tests for the dedup helpers."""

from __future__ import annotations

from spotify_sync.core.models import Song
from spotify_sync.services.dedup import missing_songs, unique_songs


def test_unique_songs_dedupes_on_normalised_key() -> None:
    songs = [
        Song(artist="Muse", title="Hysteria"),
        Song(artist="muse", title="HYSTERIA"),
        Song(artist="Muse", title="Supermassive Black Hole"),
    ]
    unique, dropped = unique_songs(songs)
    assert dropped == 1
    assert len(unique) == 2
    assert {song.title for song in unique} == {"Hysteria", "Supermassive Black Hole"}


def test_unique_songs_keeps_first_occurrence() -> None:
    songs = [
        Song(artist="Muse", title="Hysteria", album="Absolution"),
        Song(artist="muse", title="hysteria", album="Live at Wembley"),
    ]
    unique, _ = unique_songs(songs)
    assert unique[0].album == "Absolution"


def test_missing_songs_filters_present_keys() -> None:
    songs = [
        Song(artist="Muse", title="Hysteria"),
        Song(artist="Muse", title="Supermassive Black Hole"),
    ]
    library_keys = {songs[0].key}
    assert missing_songs(songs, library_keys) == [songs[1]]
