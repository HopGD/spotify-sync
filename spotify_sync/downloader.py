"""Download a filtered spotDL save file in one efficient batch."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Callable, Sequence

from .models import AppConfig, BatchDownloadResult, Song

RunCommand = Callable[..., subprocess.CompletedProcess[str]]


class SpotdlDownloader:
    """Pass one prepared save file to spotDL, allowing it to manage its queue."""

    def __init__(self, runner: RunCommand = subprocess.run, scratch_directory: Path | None = None) -> None:
        self._runner = runner
        self._scratch_directory = scratch_directory

    def download(
        self,
        songs: Sequence[Song],
        config: AppConfig,
    ) -> BatchDownloadResult:
        """Download all missing tracks with exactly one spotDL process."""
        if not songs:
            return BatchDownloadResult(True)
        config.music_directory.mkdir(parents=True, exist_ok=True)
        entries = [song.spotdl_entry for song in songs]
        if any(entry is None for entry in entries):
            return BatchDownloadResult(False, "A playlist track is missing its spotDL data.")
        if self._scratch_directory:
            self._scratch_directory.mkdir(parents=True, exist_ok=True)
        directory = str(self._scratch_directory) if self._scratch_directory else None
        with TemporaryDirectory(prefix="download-", dir=directory) as temporary_directory:
            batch_file = Path(temporary_directory) / "missing.spotdl"
            batch_file.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")
            return self._run_batch(batch_file, config)

    def _run_batch(self, batch_file: Path, config: AppConfig) -> BatchDownloadResult:
        output = config.music_directory / "{artists} - {title}.{output-ext}"
        command = [
            "spotdl", "download", str(batch_file), "--format", config.download_format,
            "--output", str(output), "--threads", str(config.threads),
        ]
        if config.overwrite:
            command.extend(("--overwrite", "force"))
        try:
            result = self._runner(
                command,
                stdout=None,
                stderr=subprocess.PIPE,
                text=True,
                check=False,
                encoding="utf-8",
            )
        except FileNotFoundError:
            return BatchDownloadResult(False, "spotDL is not installed or is not on PATH.")
        if result.returncode == 0:
            return BatchDownloadResult(True)
        return BatchDownloadResult(False, (result.stderr or "spotDL failed.").strip())
