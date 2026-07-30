"""Download cover art from a remote URL into memory."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

from ..core.exceptions import MetadataError

__all__ = ["CoverService"]

DEFAULT_TIMEOUT: Final = 15.0

if TYPE_CHECKING:
    import httpx as _httpx  # noqa: F401


def _import_httpx():
    try:
        import httpx
    except ImportError as error:
        raise MetadataError(
            "httpx is required to download cover art. "
            "Install it with `pip install httpx`."
        ) from error
    return httpx


class CoverService:
    """Fetch a cover image and persist it next to the audio file."""

    def __init__(
        self,
        *,
        http_client: Any | None = None,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        if http_client is None:
            httpx = _import_httpx()
            http_client = httpx.Client(timeout=timeout)
            self._owns_client = True
        else:
            self._owns_client = False
        self._http = http_client

    def __enter__(self) -> "CoverService":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def close(self) -> None:
        if self._owns_client:
            self._http.close()

    def fetch_to(self, url: str, target: Path) -> Path | None:
        """Download *url* and write it to *target*; return the path or ``None``."""
        if not url:
            return None
        try:
            response = self._http.get(url, follow_redirects=True)
            response.raise_for_status()
        except Exception as error:  # noqa: BLE001 — httpx isn't a hard dep
            raise MetadataError(f"Cover download failed: {error}") from error
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(response.content)
        return target

    def fetch_bytes(self, url: str) -> bytes | None:
        """Return the raw image bytes without touching disk."""
        if not url:
            return None
        try:
            response = self._http.get(url, follow_redirects=True)
            response.raise_for_status()
        except Exception as error:  # noqa: BLE001 — httpx isn't a hard dep
            raise MetadataError(f"Cover download failed: {error}") from error
        return response.content
