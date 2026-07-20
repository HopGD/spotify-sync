"""Small, side-effect-free helper functions."""

from __future__ import annotations

import re
import unicodedata


def normalize_song_text(value: str) -> str:
    """Return a stable comparison key for an artist or track title."""
    normalized = unicodedata.normalize("NFKC", value).casefold().strip()
    return re.sub(r"\s+", " ", normalized)
