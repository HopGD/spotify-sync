"""Tests for the ranking engine."""

from __future__ import annotations

import pytest

from spotify_sync.core.models import Song, VideoCandidate
from spotify_sync.engines.ranking import NEGATIVE_RULES, VideoScorer


def _candidate(
    title: str,
    uploader: str = "",
    duration: int = 223,
) -> VideoCandidate:
    return VideoCandidate(id="abc", title=title, uploader=uploader, duration=duration)


def test_official_audio_beats_random_upload() -> None:
    song = Song(artist="Muse", title="Hysteria", duration=223)
    scorer = VideoScorer()
    official = scorer.score(song, _candidate("Muse - Hysteria (Official Audio)", "Muse"))
    random_ = scorer.score(song, _candidate("Muse - Hysteria cover", "Some Uploader"))
    assert official.score > random_.score


def test_topic_channel_is_rewarded() -> None:
    song = Song(artist="Muse", title="Hysteria", duration=223)
    scorer = VideoScorer()
    ranked = scorer.score(song, _candidate("Muse - Hysteria", "MuseTopic"))
    assert "Topic channel" in ranked.reasons


def test_live_is_penalised() -> None:
    song = Song(artist="Muse", title="Hysteria", duration=223)
    scorer = VideoScorer()
    ranked = scorer.score(song, _candidate("Muse - Hysteria (Live at Wembley)"))
    assert any("Live" in reason for reason in ranked.reasons)


def test_remix_and_karaoke_penalised() -> None:
    song = Song(artist="Muse", title="Hysteria", duration=223)
    scorer = VideoScorer()
    remix = scorer.score(song, _candidate("Muse - Hysteria (Remix)"))
    karaoke = scorer.score(song, _candidate("Muse - Hysteria (Karaoke)"))
    assert remix.score < 0
    assert karaoke.score < 0


def test_duration_match_is_bonus() -> None:
    song = Song(artist="Muse", title="Hysteria", duration=223)
    scorer = VideoScorer()
    match = scorer.score(song, _candidate("Muse - Hysteria", duration=222))
    far_off = scorer.score(song, _candidate("Muse - Hysteria", duration=510))
    assert match.score > far_off.score


def test_duration_match_within_tolerance_is_bonus() -> None:
    song = Song(artist="Muse", title="Hysteria", duration=223)
    scorer = VideoScorer(duration_tolerance=5)
    exact = scorer.score(song, _candidate("Muse - Hysteria (Official Audio)", duration=223))
    assert "duration match" in exact.reasons


def test_uploader_matching_artist_adds_bonus() -> None:
    song = Song(artist="Muse", title="Hysteria", duration=223)
    scorer = VideoScorer()
    candidate = _candidate("Hysteria", uploader="Muse Official")
    ranked = scorer.score(song, candidate)
    assert ranked.score > 0


def test_rank_orders_highest_first() -> None:
    song = Song(artist="Muse", title="Hysteria", duration=223)
    candidates = [
        _candidate("Hysteria (Karaoke)", uploader="Bad"),
        _candidate("Muse - Hysteria (Official Audio)", uploader="Muse", duration=223),
        _candidate("Hysteria Live", uploader="Random"),
    ]
    ranked = VideoScorer().rank(song, candidates)
    assert ranked[0].candidate.title.endswith("(Official Audio)")
    assert all(a.score >= b.score for a, b in zip(ranked, ranked[1:]))


def test_best_returns_none_below_minimum_score() -> None:
    song = Song(artist="Muse", title="Hysteria", duration=223)
    candidates = [
        _candidate("Hysteria (Karaoke)"),
        _candidate("Hysteria (8D Slowed Reverb)"),
    ]
    assert VideoScorer().best(song, candidates, minimum_score=10) is None


def test_negative_rules_present() -> None:
    fields = {rule.field for rule in NEGATIVE_RULES}
    assert "title" in fields
    assert any(rule.points < 0 for rule in NEGATIVE_RULES)


def test_custom_rules_are_used() -> None:
    song = Song(artist="Muse", title="Hysteria")
    candidate = _candidate("Muse - Hysteria")
    scorer = VideoScorer(rules=())  # disable defaults
    assert scorer.score(song, candidate).score == 0
