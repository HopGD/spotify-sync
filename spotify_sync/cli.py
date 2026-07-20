"""Typer command definitions; workflow code lives in :mod:`spotify_sync.service`."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path
from typing import Annotated

import typer
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn
from rich.table import Table

from . import __version__
from .config import ConfigRepository
from .downloader import SpotdlDownloader
from .exceptions import ConfigError, PlaylistExportError
from .logger import create_console, print_sync_summary
from .playlist import SpotdlPlaylistExporter
from .service import SyncService, config_as_dict

app = typer.Typer(name="spotify-sync", help="Sincroniza playlists de Spotify con música local.", add_completion=False)
ProjectDirectory = Annotated[Path, typer.Option("--project-dir", file_okay=False, resolve_path=True, help="Directorio de config.json y playlists.txt.")]


def _service(project_directory: Path) -> SyncService:
    return SyncService(
        ConfigRepository.in_directory(project_directory),
        SpotdlPlaylistExporter(scratch_directory=project_directory / ".spotify-sync"),
        SpotdlDownloader(),
    )


@app.command()
def update(project_directory: ProjectDirectory = Path.cwd()) -> None:
    """Sincroniza las canciones que aún no estén en la biblioteca local."""
    console = create_console()
    try:
        with Progress(
            SpinnerColumn(), TextColumn("[progress.description]{task.description}"), BarColumn(),
            console=console,
        ) as progress:
            task_id = progress.add_task("[cyan]Exportando playlists y comparando biblioteca…[/cyan]", total=None)

            def start_downloads(total: int) -> None:
                progress.update(task_id, description="[cyan]Descargando canciones…[/cyan]", total=total)

            def advance_download(_result: object) -> None:
                progress.advance(task_id)

            report = _service(project_directory).update(start_downloads, advance_download)
    except (ConfigError, PlaylistExportError) as error:
        console.print(f"[red]Error:[/red] {error}")
        raise typer.Exit(1) from error
    if report.total_songs_from_playlists == 0:
        console.print("[yellow]No hay playlists configuradas o no contienen canciones.[/yellow]")
    print_sync_summary(console, report)


@app.command()
def clean(project_directory: ProjectDirectory = Path.cwd()) -> None:
    """Elimina únicamente temporales creados por spotify-sync."""
    console = create_console()
    removed = _service(project_directory).clean(project_directory)
    console.print("[green]Temporales eliminados.[/green]" if removed else "No hay temporales que eliminar.")


@app.command()
def doctor(project_directory: ProjectDirectory = Path.cwd()) -> None:
    """Comprueba requisitos, configuración y archivos de proyecto."""
    console = create_console()
    repository = ConfigRepository.in_directory(project_directory)
    checks: dict[str, bool] = {
        "Python 3.11+": sys.version_info >= (3, 11),
        "spotDL disponible": shutil.which("spotdl") is not None,
        "ffmpeg disponible": shutil.which("ffmpeg") is not None,
        "playlists.txt existe": repository.playlists_path.exists(),
    }
    try:
        config = repository.load()
        checks["config.json válido"] = True
        checks["Directorio Music existe"] = config.music_directory.is_dir()
    except ConfigError:
        checks["config.json válido"] = False
        checks["Directorio Music existe"] = False
    table = Table(title="Diagnóstico")
    table.add_column("Comprobación")
    table.add_column("Estado")
    for name, passed in checks.items():
        table.add_row(name, "[green]OK[/green]" if passed else "[red]FALTA[/red]")
    console.print(table)
    if not all(checks.values()):
        raise typer.Exit(1)


@app.command(name="config")
def show_config(project_directory: ProjectDirectory = Path.cwd()) -> None:
    """Muestra la configuración validada actualmente."""
    console = create_console()
    try:
        console.print(config_as_dict(_service(project_directory).config()))
    except ConfigError as error:
        console.print(f"[red]Error:[/red] {error}")
        raise typer.Exit(1) from error


@app.command()
def version() -> None:
    """Muestra la versión instalada."""
    console = create_console()
    console.print(f"spotify-sync [cyan]{__version__}[/cyan]")


def main() -> None:
    """Run the CLI and leave Ctrl+C with a clean user-facing result."""
    try:
        app()
    except KeyboardInterrupt:
        console = create_console()
        console.print("\n[yellow]Operación cancelada; los temporales se han limpiado.[/yellow]")
        raise typer.Exit(130) from None
