"""Sanity checks that the public surface imports without external deps.

The point of these tests is to make sure ``import spotify_sync`` does not
require yt-dlp / httpx / mutagen / rich / typer to be installed. When those
optional dependencies are present, the engines that use them still get
imported successfully; this just guarantees the package stays usable in
partial environments.
"""

from __future__ import annotations


def test_import_spotify_sync_no_external_deps() -> None:
    import spotify_sync

    assert spotify_sync.__version__


def test_import_core_without_external_deps() -> None:
    from spotify_sync import core

    assert core.Song
    assert core.SyncPipeline
    assert core.SpotifySyncError


def test_import_engines_without_external_deps() -> None:
    from spotify_sync.engines import download, ranking, search, sources

    assert download.DownloadEngine
    assert ranking.VideoScorer
    assert search.SearchEngine
    assert sources.MusicSource


def test_import_services_without_external_deps() -> None:
    from spotify_sync.services import CoverService, LibraryIndex, LibraryScanner

    assert CoverService
    assert LibraryIndex
    assert LibraryScanner


def test_import_metadata_without_external_deps() -> None:
    from spotify_sync.metadata import TagWriter

    assert TagWriter


def test_engines_construct_without_external_deps() -> None:
    """Constructing the engines must not require their hard deps."""
    from spotify_sync.engines.download import YtDlpDownloadEngine
    from spotify_sync.engines.ranking import VideoScorer
    from spotify_sync.engines.search import YouTubeSearchEngine

    VideoScorer()
    YouTubeSearchEngine()
    YtDlpDownloadEngine()
