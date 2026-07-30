"""Shared pytest fixtures and helpers.

Heavy dependencies (yt-dlp, httpx, mutagen, rich, typer) are *optional* at
import time. Tests that genuinely need them use the ``require_*`` markers
defined below; the rest of the suite is happy to run without them.
"""

from __future__ import annotations

import pytest


def _try_import(name: str) -> bool:
    try:
        __import__(name)
    except ImportError:
        return False
    return True


require_yt_dlp = pytest.mark.skipif(
    not _try_import("yt_dlp"),
    reason="yt-dlp is required for this test",
)
require_httpx = pytest.mark.skipif(
    not _try_import("httpx"),
    reason="httpx is required for this test",
)
require_mutagen = pytest.mark.skipif(
    not _try_import("mutagen"),
    reason="mutagen is required for this test",
)
require_rich = pytest.mark.skipif(
    not _try_import("rich"),
    reason="rich is required for this test",
)
require_typer = pytest.mark.skipif(
    not _try_import("typer"),
    reason="typer is required for this test",
)
