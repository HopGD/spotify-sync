"""Download a filtered spotDL save file in one efficient batch."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Callable, Sequence

from .models import AppConfig, BatchDownloadResult, DownloadProgress, Song

StartProcess = Callable[..., subprocess.Popen[str]]
ProgressCallback = Callable[[DownloadProgress], None]

_STATUS_PATTERN = re.compile(
    r"^(?P<song>.+): (?P<status>Getting lyrics|Searching|Getting download metadata|"
    r"Downloading|Converting|Embedding metadata|Error)$"
)
_COMPLETED_PATTERN = re.compile(r"(?P<completed>\d+)/(?P<total>\d+) complete")
_STATUS_PERCENTAGES = {
    "Getting lyrics": 5,
    "Searching": 25,
    "Getting download metadata": 40,
    "Downloading": 70,
    "Converting": 95,
    "Embedding metadata": 98,
    "Error": 100,
}


class SpotdlDownloader:
    """Pass one prepared save file to spotDL, allowing it to manage its queue."""

    def __init__(self, process_factory: StartProcess = subprocess.Popen, scratch_directory: Path | None = None) -> None:
        self._process_factory = process_factory
        self._scratch_directory = scratch_directory

    def download(
        self,
        songs: Sequence[Song],
        config: AppConfig,
        on_progress: ProgressCallback | None = None,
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
            return self._run_batch(batch_file, config, len(songs), on_progress)

    def _run_batch(
        self,
        batch_file: Path,
        config: AppConfig,
        total: int,
        on_progress: ProgressCallback | None,
    ) -> BatchDownloadResult:
        output = config.music_directory / "{artists} - {title}.{output-ext}"
        command = [
            "spotdl", "download", str(batch_file), "--format", config.download_format,
            "--output", str(output), "--threads", str(config.threads),
            "--simple-tui",
        ]
        if config.overwrite:
            command.extend(("--overwrite", "force"))
        try:
            process = self._process_factory(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
            )
        except FileNotFoundError:
            return BatchDownloadResult(False, "spotDL is not installed or is not on PATH.")
        output_lines: list[str] = []
        completed = 0
        percentage = 0.0
        if process.stdout is not None:
            for line in process.stdout:
                clean_line = line.strip()
                output_lines.append(clean_line)
                update = _progress_from_line(clean_line, total, completed, percentage)
                if update is None:
                    continue
                completed, percentage, progress = update
                if on_progress:
                    on_progress(progress)
        return_code = process.wait()
        if return_code == 0:
            return BatchDownloadResult(True)
        message = "\n".join(line for line in output_lines if line) or "spotDL failed."
        return BatchDownloadResult(False, message)


def _progress_from_line(
    line: str,
    total: int,
    completed: int,
    percentage: float,
) -> tuple[int, float, DownloadProgress] | None:
    """Translate spotDL's stable ``--simple-tui`` log lines into UI updates."""
    status_match = _STATUS_PATTERN.match(line)
    if status_match:
        status = status_match.group("status")
        current_percentage = max(
            percentage,
            (completed * 100 + _STATUS_PERCENTAGES[status]) / total,
        )
        return completed, current_percentage, DownloadProgress(
            status_match.group("song"), status, completed, total, current_percentage
        )
    completed_match = _COMPLETED_PATTERN.search(line)
    if completed_match:
        current_completed = int(completed_match.group("completed"))
        current_total = int(completed_match.group("total"))
        current_percentage = max(percentage, current_completed * 100 / current_total)
        return current_completed, current_percentage, DownloadProgress(
            "", "Completed", current_completed, current_total, current_percentage
        )
    return None
