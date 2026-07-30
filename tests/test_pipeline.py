"""Tests for :class:`SyncPipeline` orchestration."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from spotify_sync.config import AppSettings
from spotify_sync.core import SyncPipeline
from spotify_sync.core.models import (
    DownloadResult,
    RankedCandidate,
    Song,
    VideoCandidate,
)
from spotify_sync.engines.ranking import VideoScorer
from spotify_sync.services import LibraryScanner


@dataclass
class _FakeSource:
    name: str
    songs: list[Song]

    def get_songs(self) -> list[Song]:
        return list(self.songs)


@dataclass
class _FakeSearch:
    name: str = "fake"

    def search(self, song: Song, *, limit: int = 10) -> list[VideoCandidate]:
        return [
            VideoCandidate(id="vid", title=f"{song.artist} - {song.title} (Official Audio)", uploader=song.artist, duration=song.duration)
        ]


@dataclass
class _FakeDownload:
    name: str = "fake"
    output_dir: Path | None = None

    def download(
        self,
        candidate: VideoCandidate,
        output_template: str,
        output_directory: Path,
        *,
        overwrite: bool = False,
        on_progress: object | None = None,
    ) -> Path:
        path = output_directory / f"{candidate.id}.mp3"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"audio")
        self.output_dir = output_directory
        return path


@dataclass
class _FakeCover:
    bytes_payload: bytes | None = None
    url: str = ""

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def fetch_bytes(self, url: str) -> bytes | None:
        self.url = url
        return self.bytes_payload


def _pipeline(tmp_path: Path, settings: AppSettings, sources: list[_FakeSource]) -> SyncPipeline:
    return SyncPipeline(
        sources=sources,
        search_engine=_FakeSearch(),
        download_engine=_FakeDownload(),
        settings=settings,
        library=LibraryScanner(settings.music_directory),
        scorer=VideoScorer(),
        cover_service_factory=lambda: _FakeCover(b"cover-bytes"),
    )


def test_pipeline_skips_when_no_sources(tmp_path: Path) -> None:
    settings = AppSettings(music_directory=tmp_path / "Music")
    report = _pipeline(tmp_path, settings, []).run()
    assert report.pending == 0
    assert report.downloaded == 0


def test_pipeline_dedupes_across_sources(tmp_path: Path) -> None:
    song = Song(artist="Muse", title="Hysteria", duration=223)
    sources = [
        _FakeSource("a", [song, song]),
        _FakeSource("b", [song]),
    ]
    settings = AppSettings(music_directory=tmp_path / "Music")
    report = _pipeline(tmp_path, settings, sources).run()
    assert report.total_songs == 3
    assert report.unique_songs == 1
    assert report.duplicate_songs == 2


def test_pipeline_skips_songs_already_in_library(tmp_path: Path) -> None:
    music = tmp_path / "Music"
    music.mkdir()
    existing = music / "Muse - Hysteria.mp3"
    existing.write_bytes(b"old")
    song = Song(artist="Muse", title="Hysteria", duration=223)
    settings = AppSettings(music_directory=music)
    report = _pipeline(tmp_path, settings, [_FakeSource("a", [song])]).run()
    assert report.pending == 0
    assert report.downloaded == 0


def test_pipeline_downloads_pending_and_tags(tmp_path: Path) -> None:
    music = tmp_path / "Music"
    song = Song(artist="Muse", title="Hysteria", duration=223, cover_url="https://example.com/cover.jpg")
    settings = AppSettings(music_directory=music)
    report = _pipeline(tmp_path, settings, [_FakeSource("a", [song])]).run()
    assert report.pending == 1
    assert report.downloaded == 1
    assert report.failed == 0
    # No mutagen available in tests; verify the file was written.
    assert (music / "vid.mp3").exists()


def test_pipeline_reports_download_failures(tmp_path: Path) -> None:
    music = tmp_path / "Music"

    class _BoomDownload(_FakeDownload):
        def download(self, candidate, template, directory, *, overwrite=False, on_progress=None):
            raise RuntimeError("boom")

    pipeline = SyncPipeline(
        sources=[_FakeSource("a", [Song(artist="Muse", title="Hysteria", duration=223)])],
        search_engine=_FakeSearch(),
        download_engine=_BoomDownload(),
        settings=AppSettings(music_directory=music),
        library=LibraryScanner(music),
        scorer=VideoScorer(),
        cover_service_factory=lambda: _FakeCover(),
    )
    report = pipeline.run()
    assert report.downloaded == 0
    assert report.failed == 1


def test_pipeline_emits_progress_events(tmp_path: Path) -> None:
    music = tmp_path / "Music"
    song = Song(artist="Muse", title="Hysteria", duration=223)
    settings = AppSettings(music_directory=music)
    events: list = []

    def listener(event):
        events.append(event)

    pipeline = _pipeline(tmp_path, settings, [_FakeSource("a", [song])])
    report = pipeline.run(on_progress=listener)
    assert report.downloaded == 1
    phases = {event.phase for event in events}
    assert "search" in phases
    assert "download" in phases
