"""Typer command-line interface for spotify-sync.

The CLI is intentionally thin: every command wires together already-tested
components (``ConfigRepository``, :class:`SyncPipeline`, ``LibraryScanner``,
…) and never reaches into business logic directly.
"""

from __future__ import annotations

import shutil
import socket
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Annotated

import typer
from rich.progress import (
    BarColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
    TimeRemainingColumn,
)
from rich.table import Table

from . import __version__
from .config import AppSettings, ConfigRepository
from .core import SpotifySyncError, SyncPipeline
from .core.models import Song
from .engines.download import YtDlpDownloadEngine
from .engines.ranking import VideoScorer
from .engines.search import YouTubeSearchEngine
from .engines.sources import build_source
from .presentation import create_console, print_doctor, print_ranked, print_sync_summary
from .services import LibraryScanner

__all__ = ["app", "main"]

app = typer.Typer(
    name="spotify-sync",
    help="Sincroniza una biblioteca local con varias fuentes de canciones.",
    add_completion=False,
    no_args_is_help=True,
)

ProjectDirectory = Annotated[
    Path,
    typer.Option(
        "--project-dir",
        file_okay=False,
        resolve_path=True,
        help="Directorio donde vive config.json y playlists.txt.",
    ),
]


# ----------------------------------------------------------------------
# update
# ----------------------------------------------------------------------


@app.command()
def update(
    project_directory: ProjectDirectory = Path.cwd(),
    dry_run: Annotated[bool, typer.Option(help="Solo muestra qué se descargaría.")] = False,
    workers: Annotated[int | None, typer.Option(min=1, help="Sobrescribe workers.")] = None,
) -> None:
    """Sincroniza las canciones que faltan en la biblioteca local."""
    console = create_console()
    try:
        settings, urls = _load(project_directory)
        if not urls:
            console.print("[yellow]No hay fuentes configuradas (playlists.txt vacío).[/yellow]")
            return
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            TimeRemainingColumn(),
            console=console,
            transient=True,
        ) as progress:
            pipeline = _build_pipeline(settings, urls, project_directory, dry_run)
            report = pipeline.run(
                on_progress=_make_progress_listener(progress, console),
                max_workers=workers,
            )
    except SpotifySyncError as error:
        console.print(f"[red]Error:[/red] {error}")
        raise typer.Exit(1) from error
    print_sync_summary(console, report)
    if report.failed:
        raise typer.Exit(2)


# ----------------------------------------------------------------------
# doctor
# ----------------------------------------------------------------------


@app.command()
def doctor(project_directory: ProjectDirectory = Path.cwd()) -> None:
    """Comprueba Python, ``yt-dlp``, ffmpeg, internet y la configuración."""
    console = create_console()
    checks = _run_doctor_checks(project_directory)
    print_doctor(console, checks)
    if not all(passed for passed, _ in checks.values()):
        raise typer.Exit(1)


# ----------------------------------------------------------------------
# clean
# ----------------------------------------------------------------------


@app.command()
def clean(project_directory: ProjectDirectory = Path.cwd()) -> None:
    """Elimina únicamente los temporales creados por spotify-sync."""
    console = create_console()
    removed = _clean_temps(project_directory)
    if removed:
        console.print("[green]Temporales eliminados.[/green]")
    else:
        console.print("No hay temporales que eliminar.")


# ----------------------------------------------------------------------
# search
# ----------------------------------------------------------------------


@app.command()
def search(
    query: Annotated[str, typer.Argument(help="'Artista - Título'.")],
    limit: Annotated[int, typer.Option(min=1, max=50, help="Número de candidatos.")] = 10,
) -> None:
    """Muestra los candidatos y su puntuación para una sola canción."""
    console = create_console()
    artist, title = _split_query(query)
    song = Song(artist=artist or "Unknown", title=title or query)
    engine = YouTubeSearchEngine(max_results=limit)
    try:
        candidates = engine.search(song, limit=limit)
    except SpotifySyncError as error:
        console.print(f"[red]Error:[/red] {error}")
        raise typer.Exit(1) from error
    if not candidates:
        console.print("[yellow]Sin candidatos.[/yellow]")
        return
    ranked = VideoScorer().rank(song, candidates)
    print_ranked(console, query, ranked)


# ----------------------------------------------------------------------
# config
# ----------------------------------------------------------------------


@app.command(name="config")
def show_config(project_directory: ProjectDirectory = Path.cwd()) -> None:
    """Muestra la configuración validada actualmente."""
    console = create_console()
    try:
        settings = ConfigRepository.in_directory(project_directory).load()
    except SpotifySyncError as error:
        console.print(f"[red]Error:[/red] {error}")
        raise typer.Exit(1) from error
    table = Table(title="Configuración", show_header=False)
    table.add_column("Clave", style="cyan")
    table.add_column("Valor")
    for key, value in settings.to_dict().items():
        if isinstance(value, dict):
            for sub_key, sub_value in value.items():
                table.add_row(f"{key}.{sub_key}", str(sub_value))
        else:
            table.add_row(key, str(value))
    console.print(table)


# ----------------------------------------------------------------------
# stats
# ----------------------------------------------------------------------


@app.command()
def stats(project_directory: ProjectDirectory = Path.cwd()) -> None:
    """Resumen de la biblioteca local."""
    console = create_console()
    try:
        settings = ConfigRepository.in_directory(project_directory).load()
    except SpotifySyncError as error:
        console.print(f"[red]Error:[/red] {error}")
        raise typer.Exit(1) from error
    index = LibraryScanner(settings.music_directory).scan()
    if not index.songs:
        console.print("[yellow]Biblioteca vacía.[/yellow]")
        return
    table = Table(title="Biblioteca local", show_header=False)
    table.add_column("Métrica", style="cyan")
    table.add_column("Cantidad", justify="right")
    table.add_row("Archivos de audio", str(len(index)))
    table.add_row("Tamaño total", _format_size(index.paths))
    console.print(table)


# ----------------------------------------------------------------------
# version
# ----------------------------------------------------------------------


@app.command()
def version() -> None:
    """Muestra la versión instalada."""
    console = create_console()
    console.print(f"spotify-sync [cyan]{__version__}[/cyan]")


# ----------------------------------------------------------------------
# Entry point + helpers
# ----------------------------------------------------------------------


def main() -> None:
    """Run the CLI; Ctrl+C exits with a clean user-facing message."""
    try:
        app()
    except KeyboardInterrupt:
        console = create_console()
        console.print("\n[yellow]Operación cancelada.[/yellow]")
        raise typer.Exit(130) from None


# ----- helpers ----------------------------------------------------------


def _load(project_directory: Path) -> tuple[AppSettings, list[str]]:
    repo = ConfigRepository.in_directory(project_directory)
    settings = repo.load()
    urls = repo.playlist_urls()
    return settings, urls


def _build_pipeline(
    settings: AppSettings,
    urls: list[str],
    project_directory: Path,
    dry_run: bool,
) -> SyncPipeline:
    """Build a :class:`SyncPipeline` for the current ``settings`` + ``urls``.

    When *dry_run* is true, every source is replaced by an empty
    :class:`FakeSource` so the user only sees what *would* happen.
    """
    if dry_run:
        sources = [_DryRunSource(entry) for entry in urls]
    else:
        sources = [
            build_source(entry, spotify_settings=settings.spotify, project_dir=project_directory)
            for entry in urls
        ]
    library = LibraryScanner(settings.music_directory)
    return SyncPipeline(
        sources=sources,
        search_engine=YouTubeSearchEngine(max_results=settings.max_search_results),
        download_engine=YtDlpDownloadEngine(audio_format=settings.download_format),
        settings=settings,
        library=library,
        scorer=VideoScorer(duration_tolerance=settings.duration_tolerance),
    )


def _make_progress_listener(progress: Progress, console) -> Callable:
    """Build a callback that updates a Rich progress bar per phase."""
    tasks: dict[str, int] = {}

    def listener(event) -> None:
        task_id = tasks.get(event.phase)
        if task_id is None:
            task_id = progress.add_task(
                f"[cyan]{event.phase}[/cyan]",
                total=event.total or None,
            )
            tasks[event.phase] = task_id
        if event.total:
            progress.update(task_id, completed=min(event.completed, event.total), total=event.total)
        if event.detail:
            progress.update(task_id, description=f"[cyan]{event.phase}[/cyan] · {event.detail}")

    return listener


def _clean_temps(project_directory: Path) -> bool:
    targets = [
        project_directory / ".spotify-sync",
        project_directory / ".sources",
    ]
    removed = False
    for target in targets:
        if target.exists() and target.is_dir():
            shutil.rmtree(target, ignore_errors=True)
            removed = True
    return removed


def _run_doctor_checks(project_directory: Path) -> dict[str, tuple[bool, str]]:
    checks: dict[str, tuple[bool, str]] = {
        "Python 3.11+": (sys.version_info >= (3, 11), sys.version.split()[0]),
        "yt-dlp instalable": (_try_import("yt_dlp"), "módulo yt-dlp disponible"),
        "ffmpeg disponible": (shutil.which("ffmpeg") is not None, shutil.which("ffmpeg") or "no encontrado"),
        "Internet": (_internet_ok(), "conectado" if _internet_ok() else "sin conexión"),
        "playlists.txt": (
            ConfigRepository.in_directory(project_directory).playlists_path.exists(),
            str(ConfigRepository.in_directory(project_directory).playlists_path),
        ),
    }
    try:
        config = ConfigRepository.in_directory(project_directory).load()
        checks["config.json"] = (True, str(project_directory / "config.json"))
        checks["Directorio Music"] = (
            config.music_directory.is_dir(),
            str(config.music_directory),
        )
    except Exception as error:  # noqa: BLE001
        checks["config.json"] = (False, str(error))
        checks["Directorio Music"] = (False, "—")
    return checks


def _try_import(name: str) -> bool:
    try:
        __import__(name)
        return True
    except ImportError:
        return False


def _internet_ok(timeout: float = 3.0) -> bool:
    try:
        with socket.create_connection(("api.spotify.com", 443), timeout=timeout):
            return True
    except OSError:
        return False


def _split_query(query: str) -> tuple[str, str]:
    if " - " in query:
        artist, _, title = query.partition(" - ")
        return artist.strip(), title.strip()
    return "", query.strip()


def _format_size(paths: tuple[Path, ...]) -> str:
    total = sum(path.stat().st_size for path in paths if path.exists())
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if total < 1024:
            return f"{total:.1f} {unit}"
        total /= 1024
    return f"{total:.1f} PB"


class _DryRunSource:
    """Stand-in :class:`MusicSource` used by ``update --dry-run``."""

    def __init__(self, label: str) -> None:
        self.name = f"dry-run:{label}"
        self._label = label

    def get_songs(self) -> list[Song]:
        return []
