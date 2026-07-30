"""VideoScorer — pick the best :class:`VideoCandidate` for a :class:`Song`."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from ...core.models import RankedCandidate, Song, VideoCandidate
from ...utils.text import normalize_artist, normalize_song_text
from .rules import DEFAULT_RULES, NEGATIVE_RULES, ScoringRule, apply_rules

__all__ = ["VideoScorer"]


# Duration scoring constants
DURATION_MATCH_BONUS: Final = 25
DURATION_NEAR_BONUS: Final = 10
DURATION_FAR_PENALTY: Final = -40
DURATION_FAR_SECONDS: Final = 90
ARTIST_UPLOADER_MATCH_BONUS: Final = 20
ARTIST_TITLE_MATCH_BONUS: Final = 15


@dataclass(slots=True)
class VideoScorer:
    """Score candidates and choose the best one for a given song."""

    rules: Sequence[ScoringRule] = DEFAULT_RULES + NEGATIVE_RULES
    duration_tolerance: int = 5

    def score(self, song: Song, candidate: VideoCandidate) -> RankedCandidate:
        """Return a :class:`RankedCandidate` for a single (song, candidate)."""
        rule_score, reasons = apply_rules(
            title=candidate.title,
            uploader=candidate.uploader,
            rules=self.rules,
        )
        total = rule_score
        new_reasons: list[str] = list(reasons)

        total, new_reasons = self._apply_duration(
            total, new_reasons, song.duration, candidate.duration
        )
        total, new_reasons = self._apply_artist_overlap(
            total, new_reasons, song, candidate
        )
        return RankedCandidate(candidate=candidate, score=total, reasons=tuple(new_reasons))

    def rank(
        self,
        song: Song,
        candidates: Sequence[VideoCandidate],
        *,
        minimum_score: int | None = None,
    ) -> list[RankedCandidate]:
        """Return candidates sorted by score (highest first)."""
        scored = [self.score(song, candidate) for candidate in candidates]
        scored.sort(key=_score_key, reverse=True)
        if minimum_score is not None:
            scored = [ranked for ranked in scored if ranked.score >= minimum_score]
        return scored

    def best(
        self,
        song: Song,
        candidates: Sequence[VideoCandidate],
        *,
        minimum_score: int | None = None,
    ) -> RankedCandidate | None:
        """Return the best-ranked candidate, or ``None`` if nothing passes."""
        ranked = self.rank(song, candidates, minimum_score=minimum_score)
        return ranked[0] if ranked else None

    def _apply_duration(
        self,
        score: int,
        reasons: list[str],
        song_duration: int,
        candidate_duration: int,
    ) -> tuple[int, list[str]]:
        if song_duration <= 0 or candidate_duration <= 0:
            return score, reasons
        diff = abs(candidate_duration - song_duration)
        if diff <= self.duration_tolerance:
            return score + DURATION_MATCH_BONUS, reasons + ["duration match"]
        if diff <= DURATION_FAR_SECONDS:
            return score + DURATION_NEAR_BONUS, reasons + ["duration near"]
        return score + DURATION_FAR_PENALTY, reasons + ["duration far"]

    def _apply_artist_overlap(
        self,
        score: int,
        reasons: list[str],
        song: Song,
        candidate: VideoCandidate,
    ) -> tuple[int, list[str]]:
        artist_key = normalize_artist(song.artist)
        if not artist_key:
            return score, reasons
        uploader_key = normalize_song_text(candidate.uploader)
        title_key = normalize_song_text(candidate.title)
        new_score = score
        new_reasons = reasons
        if artist_key and artist_key in uploader_key:
            new_score += ARTIST_UPLOADER_MATCH_BONUS
            new_reasons = reasons + ["uploader matches artist"]
        if artist_key and artist_key in title_key:
            new_score += ARTIST_TITLE_MATCH_BONUS
            new_reasons = new_reasons + ["title mentions artist"]
        return new_score, new_reasons


def _score_key(ranked: RankedCandidate) -> int:
    return ranked.score
