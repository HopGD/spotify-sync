"""String utilities: side-effect-free, well-tested helpers."""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

__all__ = ["normalize_song_text", "normalize_artist", "normalize_title", "slugify"]


_FEAT_PATTERNS: tuple[re.Pattern[str], ...] = (
    # English "feat."
    re.compile(r"\s*[\(\[\{]\s*feat(?:uring|\.?)\s+[^\)\]\}]+[\)\]\}]\s*", re.IGNORECASE),
    # English "feat" after a hyphen
    re.compile(r"\s*-\s*feat(?:uring|\.?)\s+.+$", re.IGNORECASE),
    # Spanish "con"
    re.compile(r"\s*[\(\[\{]\s*con\s+[^\)\]\}]+[\)\]\}]\s*", re.IGNORECASE),
    # "ft." standalone
    re.compile(r"\s*[\(\[\{]\s*ft\.?\s+[^\)\]\}]+[\)\]\}]\s*", re.IGNORECASE),
    # "with" variants
    re.compile(r"\s*[\(\[\{]\s*with\s+[^\)\]\}]+[\)\]\}]\s*", re.IGNORECASE),
)

_LIVE_MARKERS: tuple[str, ...] = (
    "live",
    "en vivo",
    "en directo",
    "live version",
    "concert",
    "tour",
)

_REMIX_MARKERS: tuple[str, ...] = (
    "remix",
    "mix",
    "edit",
    "version",
    "bootleg",
    "mashup",
)

_KARAOKE_MARKERS: tuple[str, ...] = ("karaoke", "karaokê", "backing track", "instrumental backing")

_PUNCTUATION_RE = re.compile(r"[^\w\s]+", re.UNICODE)
_WHITESPACE_RE = re.compile(r"\s+", re.UNICODE)


@lru_cache(maxsize=4096)
def _strip_diacritics(value: str) -> str:
    """Decompose accented characters and drop combining marks."""
    decomposed = unicodedata.normalize("NFKD", value)
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def _clean(value: str) -> str:
    """Lowercase, strip accents, drop punctuation and collapse whitespace."""
    lowered = _strip_diacritics(value).casefold().strip()
    no_punct = _PUNCTUATION_RE.sub(" ", lowered)
    return _WHITESPACE_RE.sub(" ", no_punct).strip()


def normalize_song_text(value: str) -> str:
    """Return a stable, case- and accent-insensitive key.

    Useful for *equality* between two descriptions of the same song. It is
    intentionally lossy: punctuation, accents and case differences vanish so
    ``"Muse"`` and ``"MUSE!!"`` collide.
    """
    return _clean(value)


def _strip_parenthetical_features(value: str) -> str:
    cleaned = value
    for pattern in _FEAT_PATTERNS:
        cleaned = pattern.sub(" ", cleaned)
    return _WHITESPACE_RE.sub(" ", cleaned).strip()


def normalize_artist(artist: str) -> str:
    """Normalise an artist name for matching (case/accent/feat. insensitive)."""
    return normalize_song_text(_strip_parenthetical_features(artist))


def normalize_title(title: str) -> str:
    """Normalise a track title for matching.

    Strips trailing ``feat./ft./with`` features which sometimes leak into
    title fields but never reaches the rest of the world.
    """
    return normalize_song_text(_strip_parenthetical_features(title))


def slugify(value: str, *, max_length: int = 120) -> str:
    """Convert *value* into a filename-safe slug.

    Keeps alphanumerics, joins the rest with single ``-`` and trims length.
    """
    no_accents = _strip_diacritics(value).casefold()
    only_safe = re.sub(r"[^\w\s-]", "", no_accents, flags=re.UNICODE)
    joined = re.sub(r"[-\s]+", "-", only_safe).strip("-")
    return (joined or "untitled")[:max_length]


def contains_any(haystack: str, needles: tuple[str, ...]) -> bool:
    """Return True if *haystack* (after a basic clean) contains any of *needles*."""
    if not haystack:
        return False
    cleaned = normalize_song_text(haystack)
    return any(needle in cleaned for needle in needles)


def is_likely_live(text: str) -> bool:
    """Heuristic: ``True`` if the text mentions a live performance."""
    return contains_any(text, _LIVE_MARKERS)


def is_likely_remix(text: str) -> bool:
    """Heuristic: ``True`` if the text looks like a remix/bootleg."""
    return contains_any(text, _REMIX_MARKERS)


def is_likely_karaoke(text: str) -> bool:
    """Heuristic: ``True`` if the text looks like karaoke or instrumental backing."""
    return contains_any(text, _KARAOKE_MARKERS)
