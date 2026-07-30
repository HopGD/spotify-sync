"""Reusable Rich tables."""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

from ..core.models import RankedCandidate, SyncReport

__all__ = ["print_doctor", "print_ranked", "print_sync_summary"]

if TYPE_CHECKING:
    from rich.console import Console  # noqa: F401


def _require_rich():
    try:
        from rich.table import Table
    except ImportError as error:
        raise RuntimeError(
            "rich is required for the presentation layer. Install it with `pip install rich`."
        ) from error
    return Table


def print_sync_summary(console: Any, report: SyncReport) -> None:
    """Render the final synchronization counts."""
    Table = _require_rich()
    table = Table(title="Resumen de sincronización", show_header=False)
    table.add_column("Métrica", style="cyan")
    table.add_column("Cantidad", justify="right")
    table.add_row("Canciones obtenidas", str(report.total_songs))
    table.add_row("Únicas", str(report.unique_songs))
    table.add_row("Duplicadas", str(report.duplicate_songs))
    table.add_row("Ya en biblioteca", str(report.already_in_library))
    table.add_row("Pendientes", f"[yellow]{report.pending}[/yellow]")
    table.add_row("Descartadas por puntuación", f"[red]{report.skipped_low_score}[/red]")
    table.add_row("Descargadas", f"[green]{report.downloaded}[/green]")
    table.add_row("Fallidas", f"[red]{report.failed}[/red]")
    table.add_row("Duración", f"{report.elapsed_seconds:.1f}s")
    console.print(table)


def print_ranked(
    console: Any,
    query: str,
    ranked: Iterable[RankedCandidate],
) -> None:
    """Render a ranked list of candidates for one query."""
    Table = _require_rich()
    table = Table(title=f"Candidatos para: {query}", show_lines=False)
    table.add_column("Puntuación", justify="right", style="bold")
    table.add_column("Título", style="cyan")
    table.add_column("Canal", style="magenta")
    table.add_column("Duración", justify="right")
    table.add_column("Motivos", style="dim")
    for ranked_candidate in ranked:
        c = ranked_candidate.candidate
        score = ranked_candidate.score
        color = "green" if score >= 70 else "yellow" if score >= 30 else "red"
        table.add_row(
            f"[{color}]{score}[/{color}]",
            c.title,
            c.uploader,
            _format_duration(c.duration),
            ", ".join(ranked_candidate.reasons) or "—",
        )
    console.print(table)


def print_doctor(console: Any, checks: dict[str, tuple[bool, str]]) -> None:
    """Render a doctor report. ``checks`` maps label -> (passed, detail)."""
    Table = _require_rich()
    table = Table(title="Diagnóstico", show_header=False)
    table.add_column("Comprobación", style="cyan")
    table.add_column("Estado", justify="center")
    table.add_column("Detalle", style="dim")
    for label, (passed, detail) in checks.items():
        status = "[green]OK[/green]" if passed else "[red]FALTA[/red]"
        table.add_row(label, status, detail)
    console.print(table)


def _format_duration(seconds: int) -> str:
    if not seconds:
        return "—"
    minutes, secs = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours:d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:d}:{secs:02d}"
