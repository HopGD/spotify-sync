"""Rich presentation helpers."""

from __future__ import annotations

from rich.console import Console
from rich.table import Table

from .models import SyncReport


def create_console() -> Console:
    """Create a console at the composition boundary."""
    return Console(highlight=False)


def print_sync_summary(console: Console, report: SyncReport) -> None:
    """Render the final synchronization counts."""
    table = Table(title="Resumen de sincronización", show_header=False)
    table.add_column("Métrica", style="cyan")
    table.add_column("Cantidad", justify="right")
    table.add_row("Canciones en playlists", str(report.total_songs_from_playlists))
    table.add_row("Canciones únicas", str(report.unique_songs_from_playlists))
    table.add_row("Duplicadas", str(report.duplicate_songs))
    table.add_row("Ya descargadas", str(report.already_downloaded_count))
    table.add_row("Pendientes", f"[yellow]{report.pending_download_count}[/yellow]")
    table.add_row("Descargadas", f"[green]{report.successfully_downloaded_count}[/green]")
    table.add_row("Fallidas", f"[red]{report.failed_download_count}[/red]")
    console.print(table)
