"""``yt-dlp`` based :class:`DownloadEngine`.

Keeps a long-lived :class:`yt_dlp.YoutubeDL` instance and accepts an
``on_progress`` callback for Rich-style progress reporting.

The ``yt_dlp`` import is deferred so that ``import spotify_sync`` does not
require ``yt-dlp`` to be installed (it is only needed when actually
downloading).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ...core.exceptions import DownloadError
from ...core.models import SUPPORTED_FORMATS, VideoCandidate
from .protocol import DownloadEngine

__all__ = ["YtDlpDownloadEngine"]

ProgressCallback = Callable[[dict[str, Any]], None]

if TYPE_CHECKING:
    import yt_dlp  # noqa: F401  (only for type checkers)


def _import_yt_dlp():
    try:
        import yt_dlp
    except ImportError as error:
        raise DownloadError(
            "yt-dlp is required to download tracks. Install it with `pip install yt-dlp`."
        ) from error
    return yt_dlp


class YtDlpDownloadEngine:
    """Download audio from a chosen :class:`VideoCandidate` using ``yt-dlp``."""

    name = "yt-dlp"

    def __init__(
        self,
        *,
        audio_format: str = "mp3",
        audio_quality: str = "320",
        ffmpeg_location: str | None = None,
        ydl_options: dict[str, Any] | None = None,
    ) -> None:
        if audio_format not in SUPPORTED_FORMATS:
            raise ValueError(f"Unsupported audio format: {audio_format}")
        self._format = audio_format
        self._quality = audio_quality
        self._ffmpeg_location = ffmpeg_location
        self._extra_options = ydl_options or {}

    def download(
        self,
        candidate: VideoCandidate,
        output_template: str,
        output_directory: Path,
        *,
        overwrite: bool = False,
        on_progress: ProgressCallback | None = None,
    ) -> Path:
        output_directory.mkdir(parents=True, exist_ok=True)
        url = candidate.watch_url
        yt_dlp = _import_yt_dlp()
        options = self._build_options(output_template, output_directory, overwrite, on_progress)
        try:
            with yt_dlp.YoutubeDL(options) as ydl:
                info = ydl.extract_info(url, download=True)
        except yt_dlp.utils.DownloadError as error:
            raise DownloadError(str(error), url=url) from error
        return _resolve_output_path(info, output_directory, output_template, self._format)

    def _build_options(
        self,
        output_template: str,
        output_directory: Path,
        overwrite: bool,
        on_progress: ProgressCallback | None,
    ) -> dict[str, Any]:
        options: dict[str, Any] = {
            "format": "bestaudio/best",
            "outtmpl": str(output_directory / output_template),
            "restrictfilenames": True,
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "writethumbnail": False,
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": self._format,
                    "preferredquality": self._quality,
                },
                {"key": "FFmpegMetadata"},
            ],
        }
        if self._ffmpeg_location:
            options["ffmpeg_location"] = self._ffmpeg_location
        if on_progress is not None:
            options["progress_hooks"] = [on_progress]
        options.update(self._extra_options)
        if not overwrite:
            options["no_overwrites"] = True
        return options


def _resolve_output_path(
    info: Any,
    output_directory: Path,
    output_template: str,
    audio_format: str,
) -> Path:
    """Find the file ``yt-dlp`` wrote, post-processing considered."""
    if isinstance(info, dict):
        requested_downloads = info.get("requested_downloads") or []
        if requested_downloads:
            filepath = requested_downloads[0].get("filepath")
            if filepath:
                return Path(filepath)
    # Fallback: search the output directory for a recently written audio file.
    candidates = sorted(
        (
            path
            for path in output_directory.iterdir()
            if path.is_file() and path.suffix.lstrip(".").lower() == audio_format
        ),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if candidates:
        return candidates[0]
    raise DownloadError(
        f"yt-dlp did not produce an audio file in {output_directory}",
        url=str(output_template),
    )
