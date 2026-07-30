"""Tests for ``spotify_sync.core.models``."""

from __future__ import annotations

import pytest

from spotify_sync.core.models import (
    AUDIO_EXTENSIONS,
    SUPPORTED_FORMATS,
    RankedCandidate,
    Song,
    SyncReport,
    VideoCandidate,
)


def test_song_requires_artist() -> None:
    with pytest.raises(ValueError):
        Song(artist="", title="Hysteria")


def test_song_requires_title() -> None:
    with pytest.raises(ValueError):
        Song(artist="Muse", title="")


def test_song_key_normalises_text() -> None:
    a = Song(artist="MUSE", title="Hysteria")
    b = Song(artist="muse", title="hysteria  ")
    assert a.key == b.key


def test_song_display() -> None:
    assert Song(artist="Muse", title="Hysteria").display == "Muse - Hysteria"


def test_video_candidate_requires_id_or_url() -> None:
    with pytest.raises(ValueError):
        VideoCandidate(id="", title="x", url="")


def test_video_candidate_watch_url_falls_back() -> None:
    assert VideoCandidate(id="abc", title="x").watch_url.endswith("abc")
    assert VideoCandidate(id="", title="x", url="https://example.com/v").watch_url == "https://example.com/v"


def test_ranked_candidate_is_sortable() -> None:
    a = RankedCandidate(candidate=VideoCandidate(id="a", title="A"), score=10)
    b = RankedCandidate(candidate=VideoCandidate(id="b", title="B"), score=20)
    assert a < b


def test_supported_formats_and_extensions_match() -> None:
    assert SUPPORTED_FORMATS == frozenset({"mp3", "flac", "opus", "m4a", "wav"})
    assert AUDIO_EXTENSIONS == frozenset({".mp3", ".flac", ".m4a", ".opus", ".wav"})


def test_sync_report_default_values() -> None:
    report = SyncReport()
    assert report.total_songs == 0
    assert report.downloaded == 0
    assert report.failed == 0
    assert report.sources == []
