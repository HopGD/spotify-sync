"""Application workflow orchestration, kept outside the command definitions."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from shutil import rmtree
from typing import Callable

from .config import ConfigRepository
from .downloader import SpotdlDownloader
from .models import AppConfig, DownloadProgress, DownloadResult, SyncReport
from .playlist import SpotdlPlaylistExporter, collect_unique_songs
from .scanner import scan_local_music


class SyncService:
    """Coordinate playlist export, local scanning, and missing-track downloads."""

    def __init__(self, repository: ConfigRepository, exporter: SpotdlPlaylistExporter, downloader: SpotdlDownloader) -> None:
        self._repository = repository
        self._exporter = exporter
        self._downloader = downloader

    def update(
        self,
        on_download_start: Callable[[int], None] | None = None,
        on_download_progress: Callable[[DownloadProgress], None] | None = None,
    ) -> SyncReport:
        """Run an update; individual download errors are represented in the report."""
        config = self._repository.load()
        urls = self._repository.playlist_urls()
        report = SyncReport()
        if not urls:
            return report
        counts, playlist_songs = collect_unique_songs(urls, self._exporter)
        local_keys = scan_local_music(config.music_directory)
        missing = [song for key, song in playlist_songs.items() if key not in local_keys]
        report.playlist_song_counts = counts
        report.total_songs_from_playlists = sum(counts.values())
        report.unique_songs_from_playlists = len(playlist_songs)
        report.duplicate_songs = report.total_songs_from_playlists - report.unique_songs_from_playlists
        report.already_downloaded_count = report.unique_songs_from_playlists - len(missing)
        report.pending_download_count = len(missing)
        if on_download_start:
            on_download_start(len(missing))
        batch_result = self._downloader.download(missing, config, on_download_progress)
        downloaded_keys = scan_local_music(config.music_directory)
        results = [
            DownloadResult(song, song.key in downloaded_keys, "" if song.key in downloaded_keys else batch_result.message)
            for song in missing
        ]
        report.successfully_downloaded_count = sum(result.success for result in results)
        report.failed_download_count = len(results) - report.successfully_downloaded_count
        return report

    def config(self) -> AppConfig:
        """Load the current validated configuration."""
        return self._repository.load()

    def clean(self, project_directory: Path) -> bool:
        """Remove only the application's explicit project-local temporary directory."""
        temp_directory = project_directory / ".spotify-sync"
        if not temp_directory.exists():
            return False
        rmtree(temp_directory)
        return True


def config_as_dict(config: AppConfig) -> dict[str, object]:
    """Serialize config for presentation without exposing pathlib objects."""
    values = asdict(config)
    values["music_directory"] = str(values["music_directory"])
    return values
