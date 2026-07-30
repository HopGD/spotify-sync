"""YouTube search engine implemented on top of ``yt-dlp``'s Python API.

We deliberately use the *Python* API rather than spawning a CLI process per
song. ``yt-dlp`` keeps a single ``YoutubeDL`` instance reusable for many
``extract_info`` calls.

The ``yt_dlp`` import is deferred so importing the module does not require
``yt-dlp`` to be installed.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

from ...core.exceptions import SearchError
from ...core.models import Song, VideoCandidate
from .protocol import SearchEngine

__all__ = ["YouTubeSearchEngine"]

if TYPE_CHECKING:
    import yt_dlp  # noqa: F401


def _import_yt_dlp():
    try:
        import yt_dlp
    except ImportError as error:
        raise SearchError(
            "yt-dlp is required to search YouTube. Install it with `pip install yt-dlp`."
        ) from error
    return yt_dlp


class YouTubeSearchEngine:
    """Search YouTube (via ``yt-dlp``) for candidates of a given song."""

    name = "youtube"

    def __init__(
        self,
        *,
        max_results: int = 10,
        ydl_options: dict[str, Any] | None = None,
    ) -> None:
        self._max_results = max_results
        options = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "extract_flat": True,
            "noplaylist": True,
        }
        if ydl_options:
            options.update(ydl_options)
        self._options = options

    def search(self, song: Song, *, limit: int | None = None) -> list[VideoCandidate]:
        query = self._build_query(song)
        if not query:
            return []
        results = max(1, min(limit or self._max_results, 50))
        yt_dlp = _import_yt_dlp()
        try:
            with yt_dlp.YoutubeDL(self._options) as ydl:
                payload = ydl.extract_info(f"ytsearch{results}:{query}", download=False)
        except yt_dlp.utils.DownloadError as error:
            raise SearchError(f"YouTube search failed: {error}") from error
        return list(_candidates_from_payload(payload))

    @staticmethod
    def _build_query(song: Song) -> str:
        parts: list[str] = []
        if song.artist:
            parts.append(song.artist)
        if song.title:
            parts.append(song.title)
        return " - ".join(parts)


def _candidates_from_payload(payload: Any) -> Iterable[VideoCandidate]:
    if not isinstance(payload, dict):
        return ()
    entries = payload.get("entries") or ()
    candidates: list[VideoCandidate] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        video_id = str(entry.get("id") or "").strip()
        title = str(entry.get("title") or "").strip()
        if not video_id or not title:
            continue
        candidates.append(
            VideoCandidate(
                id=video_id,
                title=title,
                uploader=str(entry.get("uploader") or entry.get("channel") or "").strip(),
                duration=_maybe_int(entry.get("duration")),
                view_count=_maybe_int(entry.get("view_count")) or 0,
                url=str(entry.get("url") or entry.get("webpage_url") or "").strip(),
            )
        )
    return candidates


def _maybe_int(value: Any) -> int:
    if value is None or isinstance(value, bool):
        return 0
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0
