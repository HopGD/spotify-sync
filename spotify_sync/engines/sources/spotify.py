"""Spotify playlist source using the Spotify Web API (Client Credentials flow).

Only public playlists are supported because Client Credentials does not give
access to user-specific resources. Each :class:`SpotifySource` instance caches
the bearer token until it expires.

The ``httpx`` import is deferred so importing the rest of the package does
not require the Web API dependencies to be installed.
"""

from __future__ import annotations

import re
import time
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any, Final

from ...core.exceptions import SourceError
from ...core.models import Song

__all__ = ["SpotifyClient", "SpotifySource"]

if TYPE_CHECKING:
    import httpx as _httpx  # noqa: F401


def _import_httpx():
    try:
        import httpx
    except ImportError as error:
        raise SourceError(
            "httpx is required to query the Spotify Web API. "
            "Install it with `pip install httpx`."
        ) from error
    return httpx


_PLAYLIST_ID_RE: Final = re.compile(r"^(?:spotify:playlist:|https?://[^/]*spotify\.com/playlist/)([A-Za-z0-9]+)")
_TOKEN_URL: Final = "https://accounts.spotify.com/api/token"
_API_BASE: Final = "https://api.spotify.com/v1"


class SpotifyClient:
    """Thin wrapper around the Spotify Web API.

    Keeps a token cache and exposes the few endpoints the project needs. The
    client intentionally knows nothing about :class:`Song`; it just hands out
    raw JSON.
    """

    def __init__(
        self,
        client_id: str,
        client_secret: str,
        *,
        http_client: Any | None = None,
        timeout: float = 15.0,
    ) -> None:
        if not client_id or not client_secret:
            raise SourceError(
                "Spotify credentials are missing. Configure spotify.client_id and spotify.client_secret."
            )
        self._client_id = client_id
        self._client_secret = client_secret
        self._timeout = timeout
        if http_client is None:
            httpx = _import_httpx()
            http_client = httpx.Client(timeout=timeout)
            self._owns_client = True
        else:
            self._owns_client = False
        self._http = http_client
        self._token: str | None = None
        self._token_expiry: float = 0.0

    def __enter__(self) -> "SpotifyClient":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def close(self) -> None:
        if self._owns_client:
            self._http.close()

    def playlist(self, playlist_id: str) -> dict[str, Any]:
        """Fetch one playlist object."""
        return self._get(f"/playlists/{playlist_id}")

    def playlist_tracks(self, playlist_id: str) -> list[dict[str, Any]]:
        """Fetch every track of a playlist, following the ``next`` cursor."""
        first = self._get(f"/playlists/{playlist_id}/tracks", params={"limit": 100})
        items = list(first.get("items", []) or [])
        url = first.get("next")
        while url:
            page = self._http.get(url, headers=self._auth_headers(), timeout=self._timeout)
            page.raise_for_status()
            data = page.json()
            items.extend(data.get("items", []) or [])
            url = data.get("next")
        return items

    def _get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        response = self._http.get(
            f"{_API_BASE}{path}",
            headers=self._auth_headers(),
            params=params,
            timeout=self._timeout,
        )
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            raise SourceError(
                f"Spotify API {path} returned {error.response.status_code}: {error.response.text[:200]}"
            ) from error
        return response.json()

    def _auth_headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._ensure_token()}"}

    def _ensure_token(self) -> str:
        if self._token and time.time() < self._token_expiry - 30:
            return self._token
        response = self._http.post(
            _TOKEN_URL,
            data={"grant_type": "client_credentials"},
            auth=(self._client_id, self._client_secret),
            timeout=self._timeout,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            raise SourceError(
                f"Spotify token request failed ({error.response.status_code}). Check client_id and client_secret."
            ) from error
        payload = response.json()
        self._token = str(payload["access_token"])
        self._token_expiry = time.time() + int(payload.get("expires_in", 3600))
        return self._token


class SpotifySource:
    """A :class:`MusicSource` backed by one or more Spotify playlist URLs."""

    name = "spotify"

    def __init__(self, client: SpotifyClient, playlist_urls: Iterable[str]) -> None:
        self._client = client
        self._playlist_urls = list(playlist_urls)
        if not self._playlist_urls:
            raise SourceError("SpotifySource requires at least one playlist URL.")

    def get_songs(self) -> list[Song]:
        songs: list[Song] = []
        for url in self._playlist_urls:
            playlist_id = _extract_playlist_id(url)
            if not playlist_id:
                raise SourceError(f"Not a valid Spotify playlist URL: {url}")
            songs.extend(_songs_from_playlist_items(self._client.playlist_tracks(playlist_id)))
        return songs


def _extract_playlist_id(value: str) -> str | None:
    match = _PLAYLIST_ID_RE.match(value.strip())
    return match.group(1) if match else None


def _songs_from_playlist_items(items: list[dict[str, Any]]) -> list[Song]:
    songs: list[Song] = []
    for item in items:
        track = item.get("track") if isinstance(item, dict) else None
        if not track or not isinstance(track, dict):
            continue
        try:
            songs.append(_song_from_track(track))
        except ValueError:
            continue
    return songs


def _song_from_track(track: dict[str, Any]) -> Song:
    artist = _first_artist(track.get("artists"))
    title = str(track.get("name") or "").strip()
    if not artist or not title:
        raise ValueError("Track without artist or title")
    album = track.get("album") or {}
    return Song(
        artist=artist,
        title=title,
        album=str(album.get("name") or ""),
        track_number=_maybe_int(track.get("track_number")),
        disc_number=_maybe_int(track.get("disc_number")),
        duration=int(track.get("duration_ms", 0) or 0) // 1000,
        isrc=str(track.get("external_ids", {}).get("isrc") or ""),
        release_date=str(album.get("release_date") or ""),
        cover_url=_largest_image(album.get("images") or []),
        source_ids={"spotify": str(track.get("id") or "")},
    )


def _first_artist(value: Any) -> str:
    if not isinstance(value, list) or not value:
        return ""
    first = value[0]
    if isinstance(first, dict):
        name = first.get("name", "")
    else:
        name = first
    return str(name or "").strip()


def _largest_image(images: Any) -> str:
    if not isinstance(images, list) or not images:
        return ""
    best = max(
        (img for img in images if isinstance(img, dict) and img.get("url")),
        key=lambda img: int(img.get("width", 0) or 0) * int(img.get("height", 0) or 0),
        default=None,
    )
    return str(best["url"]) if best else ""


def _maybe_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None


__all__ = ["SpotifyClient", "SpotifySource"]
