"""Download track queries through spotDL."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Callable, Iterable

from .models import AppConfig, DownloadResult, Song

RunCommand = Callable[..., subprocess.CompletedProcess[str]]


class SpotdlDownloader:
    """Invoke one independent spotDL process per track so failures are isolated."""

    def __init__(self, runner: RunCommand = subprocess.run) -> None:
        self._runner = runner

    def download(
        self,
        songs: Iterable[Song],
        config: AppConfig,
        on_result: Callable[[DownloadResult], None] | None = None,
    ) -> list[DownloadResult]:
        """Download every song and return an outcome for each attempted track."""
        config.music_directory.mkdir(parents=True, exist_ok=True)
        results: list[DownloadResult] = []
        for song in songs:
            result = self._download_one(song, config)
            results.append(result)
            if on_result:
                on_result(result)
        return results

    def _download_one(self, song: Song, config: AppConfig) -> DownloadResult:
        query = str(song)
        output = config.music_directory / "{artists} - {title}.{output-ext}"
        command = [
            "spotdl", "download", query, "--format", config.download_format,
            "--output", str(output), "--threads", str(config.threads),
        ]
        if config.overwrite:
            command.extend(("--overwrite", "force"))
        try:
            result = self._runner(command, capture_output=True, text=True, check=True, encoding="utf-8")
            return DownloadResult(song, True, result.stdout.strip())
        except FileNotFoundError:
            return DownloadResult(song, False, "spotDL is not installed or is not on PATH.")
        except subprocess.CalledProcessError as error:
            message = (error.stderr or error.stdout or "spotDL failed.").strip()
            return DownloadResult(song, False, message)
