"""Synchronisation pipeline.

This is where the four engines meet: sources are queried, songs are deduped,
candidates are searched and ranked, and missing tracks are downloaded with a
:class:`ThreadPoolExecutor`. The pipeline knows nothing about the CLI; it
returns a :class:`SyncReport` and accepts callbacks for progress reporting.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from ..config import AppSettings
from ..engines.ranking import VideoScorer
from ..engines.sources import MusicSource
from ..metadata import TagWriter
from ..services import CoverService, LibraryScanner, missing_songs, unique_songs
from .models import DownloadResult, RankedCandidate, SourceStats, SyncReport

if TYPE_CHECKING:
    from ..engines.download import DownloadEngine  # noqa: F401
    from ..engines.search import SearchEngine  # noqa: F401

__all__ = ["SyncPipeline", "ProgressEvent", "ProgressListener"]


@dataclass(slots=True)
class ProgressEvent:
    """One unit of progress emitted by :meth:`SyncPipeline.run`."""

    phase: str  # "search" | "download" | "metadata"
    completed: int
    total: int
    song: str = ""
    detail: str = ""


ProgressListener = Callable[[ProgressEvent], None]


@dataclass(slots=True)
class SyncPipeline:
    """Orchestrate the four engines to bring the library up to date."""

    sources: Sequence[MusicSource]
    search_engine: SearchEngine
    download_engine: DownloadEngine
    settings: AppSettings
    library: LibraryScanner
    scorer: VideoScorer = field(default_factory=VideoScorer)
    cover_service_factory: Callable[[], CoverService] | None = field(default=None)
    tag_writer: TagWriter = field(default_factory=TagWriter)

    def __post_init__(self) -> None:
        if self.cover_service_factory is None:
            self.cover_service_factory = CoverService

    def run(
        self,
        *,
        on_progress: ProgressListener | None = None,
        max_workers: int | None = None,
    ) -> SyncReport:
        """Run the full pipeline and return a populated :class:`SyncReport`."""
        started = time.monotonic()
        report = SyncReport()
        all_songs = self._collect_songs(report)
        if not all_songs:
            report.elapsed_seconds = time.monotonic() - started
            return report

        library_index = self.library.scan()
        pending = missing_songs(all_songs, library_index.keys)
        report.unique_songs = len(all_songs)
        report.already_in_library = report.unique_songs - len(pending)
        report.pending = len(pending)

        if not pending:
            report.elapsed_seconds = time.monotonic() - started
            return report

        chosen = self._choose_candidates(pending, report, on_progress)
        if chosen:
            self._download_all(chosen, report, on_progress, max_workers)
        report.elapsed_seconds = time.monotonic() - started
        return report

    # ------------------------------------------------------------------
    # Phase 1: collect songs from every source and dedupe across them.
    # ------------------------------------------------------------------

    def _collect_songs(self, report: SyncReport) -> list[Song]:
        aggregated: list[Song] = []
        for source in self.sources:
            try:
                songs = source.get_songs()
            except Exception as error:  # noqa: BLE001 — surface in report
                report.sources.append(SourceStats(name=source.name, error=str(error)))
                continue
            unique, _dropped = unique_songs(songs)
            report.sources.append(
                SourceStats(
                    name=source.name,
                    raw_count=len(songs),
                    unique_count=len(unique),
                )
            )
            aggregated.extend(unique)
        report.total_songs = sum(s.raw_count for s in report.sources)
        unique, duplicates = unique_songs(aggregated)
        report.duplicate_songs = duplicates
        report.unique_songs = len(unique)
        return unique

    # ------------------------------------------------------------------
    # Phase 2: search + rank.
    # ------------------------------------------------------------------

    def _choose_candidates(
        self,
        pending: Iterable[Song],
        report: SyncReport,
        on_progress: ProgressListener | None,
    ) -> list[tuple[Song, RankedCandidate]]:
        pending_list = list(pending)
        total = len(pending_list)
        chosen: list[tuple[Song, RankedCandidate]] = []
        for index, song in enumerate(pending_list, start=1):
            try:
                candidates = self.search_engine.search(song, limit=self.settings.max_search_results)
            except Exception as error:  # noqa: BLE001 — surface as failure later
                report.failed += 1
                if on_progress:
                    on_progress(
                        ProgressEvent(
                            phase="search",
                            completed=index,
                            total=total,
                            song=song.display,
                            detail=f"error: {error}",
                        )
                    )
                continue
            best = self.scorer.best(
                song, candidates, minimum_score=self.settings.minimum_score
            )
            if best is None:
                report.skipped_low_score += 1
                if on_progress:
                    on_progress(
                        ProgressEvent(
                            phase="search",
                            completed=index,
                            total=total,
                            song=song.display,
                            detail="no candidate",
                        )
                    )
                continue
            chosen.append((song, best))
            if on_progress:
                on_progress(
                    ProgressEvent(
                        phase="search",
                        completed=index,
                        total=total,
                        song=song.display,
                        detail=f"score={best.score}",
                    )
                )
        return chosen

    # ------------------------------------------------------------------
    # Phase 3: parallel downloads + tag writing.
    # ------------------------------------------------------------------

    def _download_all(
        self,
        chosen: list[tuple[Song, RankedCandidate]],
        report: SyncReport,
        on_progress: ProgressListener | None,
        max_workers: int | None,
    ) -> None:
        workers = max_workers or self.settings.workers
        total = len(chosen)
        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="spotify-sync") as pool:
            futures = {
                pool.submit(self._process_one, song, ranked, on_progress, total): song
                for song, ranked in chosen
            }
            for future in as_completed(futures):
                result = future.result()
                if result.success:
                    report.downloaded += 1
                else:
                    report.failed += 1
                if on_progress:
                    detail = "ok" if result.success else (result.message or "failed")
                    on_progress(
                        ProgressEvent(
                            phase="download",
                            completed=report.downloaded + report.failed,
                            total=total,
                            song=result.song.display,
                            detail=detail,
                        )
                    )

    def _process_one(
        self,
        song: Song,
        ranked: RankedCandidate,
        on_progress: ProgressListener | None,
        total: int,
    ) -> DownloadResult:
        template = f"{song.artist} - {song.title}.%(ext)s"
        try:
            output_path = self.download_engine.download(
                ranked.candidate,
                template,
                self.settings.music_directory,
                overwrite=self.settings.overwrite,
                on_progress=_progress_hook(on_progress, song, total),
            )
        except Exception as error:  # noqa: BLE001 — surface as failure
            return DownloadResult(song, ranked, False, message=str(error))

        cover = self._fetch_cover(song)
        try:
            self.tag_writer.write(output_path, song, cover=cover)
        except Exception as error:  # noqa: BLE001 — tagging is best-effort
            return DownloadResult(
                song,
                ranked,
                True,
                output_path=output_path,
                message=f"tags failed: {error}",
            )
        return DownloadResult(song, ranked, True, output_path=output_path, message="ok")

    def _fetch_cover(self, song: Song) -> bytes | None:
        if not song.cover_url:
            return None
        try:
            with self.cover_service_factory() as cover:
                return cover.fetch_bytes(song.cover_url)
        except Exception:
            return None


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------


def _progress_hook(on_progress: ProgressListener | None, song: Song, total: int):
    def hook(progress_dict: dict) -> None:
        if not on_progress:
            return
        status = progress_dict.get("status", "")
        if status != "downloading":
            return
        percent = progress_dict.get("_percent_str") or ""
        on_progress(
            ProgressEvent(
                phase="download",
                completed=int(progress_dict.get("downloaded_bytes", 0) or 0),
                total=int(progress_dict.get("total_bytes", 0) or 0) or total,
                song=song.display,
                detail=str(percent).strip(),
            )
        )

    return hook
