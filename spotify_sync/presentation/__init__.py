"""Rich presentation: console, tables, progress."""

from __future__ import annotations

from .console import create_console
from .tables import print_doctor, print_ranked, print_sync_summary

__all__ = [
    "create_console",
    "print_doctor",
    "print_ranked",
    "print_sync_summary",
]
