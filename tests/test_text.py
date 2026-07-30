"""Tests for ``spotify_sync.utils.text``."""

from __future__ import annotations

import pytest

from spotify_sync.utils.text import (
    contains_any,
    is_likely_karaoke,
    is_likely_live,
    is_likely_remix,
    normalize_artist,
    normalize_song_text,
    normalize_title,
    slugify,
)


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Muse", "muse"),
        ("MUSE", "muse"),
        ("  Hysteria ", "hysteria"),
        ("Héllo", "hello"),
        ("Niña", "nina"),
        ("Sigur Rós", "sigur ros"),
        ("AC/DC", "ac dc"),
        ("Artist!! Name??" "  With—dash", "artist name with dash"),
    ],
)
def test_normalize_song_text_is_case_and_accent_insensitive(raw: str, expected: str) -> None:
    assert normalize_song_text(raw) == expected


def test_normalize_collapses_whitespace() -> None:
    assert normalize_song_text("Foo    \t Bar") == "foo bar"


def test_normalize_artist_strips_feat_clause() -> None:
    assert normalize_artist("Muse (feat. Bellamy)") == "muse"
    assert normalize_artist("Muse feat. Bellamy") == "muse"
    assert normalize_artist("Muse ft. Bellamy") == "muse"
    assert normalize_artist("Muse (con Héroes del Silencio)") == "muse"


def test_normalize_title_strips_feat_clause() -> None:
    assert normalize_title("Hysteria (feat. Someone)") == "hysteria"
    assert normalize_title("Hysteria ft. Someone") == "hysteria"


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Muse Live at Wembley", True),
        ("Song (En Vivo)", True),
        ("Song (Concert Version)", True),
        ("Original Studio Cut", False),
    ],
)
def test_is_likely_live(text: str, expected: bool) -> None:
    assert is_likely_live(text) is expected


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Song (Karaoke Version)", True),
        ("Backing Track", True),
        ("Instrumental", False),  # not classified as karaoke here
    ],
)
def test_is_likely_karaoke(text: str, expected: bool) -> None:
    assert is_likely_karaoke(text) is expected


def test_is_likely_remix_detects_remixes_and_mashups() -> None:
    assert is_likely_remix("Song (Remix)") is True
    assert is_likely_remix("Song (Bootleg)") is True
    assert is_likely_remix("Song (Mashup)") is True
    assert is_likely_remix("Original") is False


def test_contains_any_basic() -> None:
    assert contains_any("Hello World", ("world", "missing")) is True
    assert contains_any("", ("anything",)) is False


def test_slugify_removes_dangerous_characters() -> None:
    assert slugify("Muse: Hystéria!?") == "muse-hysteria"
    assert slugify("/tmp/file?.mp3").startswith("tmpfile")


def test_slugify_handles_empty() -> None:
    assert slugify("") == "untitled"
    assert slugify("   ///  ") == "untitled"
