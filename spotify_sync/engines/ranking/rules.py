"""Scoring rules for the ranking engine.

Each rule inspects a candidate's title or uploader and either adds or removes
points. The numbers are *defaults*; tests use them but the
:class:`VideoScorer` is happy to accept any custom set.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

__all__ = ["ScoringRule", "DEFAULT_RULES", "NEGATIVE_RULES", "apply_rules"]


@dataclass(frozen=True, slots=True)
class ScoringRule:
    """One regex-based contribution to a candidate's score."""

    pattern: str
    points: int
    field: str  # "title" or "uploader"
    description: str

    @property
    def compiled(self):
        import re

        return re.compile(self.pattern, re.IGNORECASE)


# Positive signals (the things we *want*).
DEFAULT_RULES: tuple[ScoringRule, ...] = (
    ScoringRule(r"\bofficial\s+audio\b", 60, "title", "Official Audio"),
    ScoringRule(r"\bofficial\s+video\b", 55, "title", "Official Video"),
    ScoringRule(r"\baudio\b(?!\s+only)", 35, "title", "Audio"),
    ScoringRule(r"\bofficial\b", 30, "title", "Official"),
    ScoringRule(r"\btopic$", 50, "uploader", "Topic channel"),
    ScoringRule(r"\bvevo\b", 40, "uploader", "VEVO"),
    ScoringRule(r"\bvevo\b", 35, "title", "VEVO (title)"),
    ScoringRule(r"\b(?:lyric|lyrics?)\s+video\b", 25, "title", "Lyrics video"),
    ScoringRule(r"\bvisuali[sz]er\b", 15, "title", "Visualizer"),
)


# Negative signals (things we *don't* want). Stronger penalties first.
NEGATIVE_RULES: tuple[ScoringRule, ...] = (
    ScoringRule(r"\b(?:8d)\b", -40, "title", "8D"),
    ScoringRule(r"\bslowed(?:\s+and\s+reverb)?\b", -40, "title", "Slowed"),
    ScoringRule(r"\breverb\b", -40, "title", "Reverb"),
    ScoringRule(r"\bbass\s+boost(?:ed)?\b", -50, "title", "Bass Boost"),
    ScoringRule(r"\bnightcore\b", -50, "title", "Nightcore"),
    ScoringRule(r"\bremix\b", -60, "title", "Remix"),
    ScoringRule(r"\binstrumental\b", -70, "title", "Instrumental"),
    ScoringRule(r"\bkaraok[eéê]\b", -70, "title", "Karaoke"),
    ScoringRule(r"\bbacking\s+track\b", -70, "title", "Backing track"),
    ScoringRule(r"\b(?:live|en\s+vivo|en\s+directo)\b", -80, "title", "Live"),
    ScoringRule(r"\bconcert\b", -50, "title", "Concert"),
    ScoringRule(r"\btour\b", -40, "title", "Tour"),
    ScoringRule(r"\bchipmunk(?:s)?\b", -60, "title", "Chipmunks"),
    ScoringRule(r"\bparod(?:y|ies)\b", -60, "title", "Parody"),
    ScoringRule(r"\bcover\b(?!\s+by)", -25, "title", "Cover"),
    ScoringRule(r"\breaction\b", -45, "title", "Reaction"),
    ScoringRule(r"\bmashup\b", -55, "title", "Mashup"),
    ScoringRule(r"\bbootleg\b", -55, "title", "Bootleg"),
    ScoringRule(r"\btribute\b", -55, "title", "Tribute"),
)


def apply_rules(
    *,
    title: str,
    uploader: str,
    rules: Sequence[ScoringRule] = DEFAULT_RULES + NEGATIVE_RULES,
) -> tuple[int, tuple[str, ...]]:
    """Sum up rule scores and return ``(score, reasons)``."""
    total = 0
    reasons: list[str] = []
    haystacks = {"title": title, "uploader": uploader}
    for rule in rules:
        if rule.field not in haystacks:
            continue
        haystack = haystacks[rule.field]
        if not haystack:
            continue
        if rule.compiled.search(haystack):
            total += rule.points
            reasons.append(rule.description)
    return total, tuple(reasons)
