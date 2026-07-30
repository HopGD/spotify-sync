"""Rich presentation helpers (console, progress, tables)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

__all__ = ["create_console"]

if TYPE_CHECKING:
    from rich.console import Console  # noqa: F401


def _import_console() -> Any:
    try:
        from rich.console import Console
    except ImportError as error:
        raise RuntimeError(
            "rich is required for the presentation layer. Install it with `pip install rich`."
        ) from error
    return Console


def create_console() -> Any:
    """Create a :class:`rich.console.Console` with sane defaults."""
    Console = _import_console()
    return Console(highlight=False, soft_wrap=True)
