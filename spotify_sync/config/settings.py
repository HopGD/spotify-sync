"""Configuration repository: validates and persists ``config.json`` and
``playlists.txt``.

The repository is intentionally dumb: it reads JSON, validates shape and
returns frozen dataclasses. Anything beyond that lives in the pipeline.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any, Final

from ..core.exceptions import ConfigError
from ..core.models import SUPPORTED_FORMATS

__all__ = [
    "SpotifySettings",
    "AppSettings",
    "ConfigRepository",
    "DEFAULT_CONFIG_FILENAME",
    "DEFAULT_PLAYLISTS_FILENAME",
]

DEFAULT_CONFIG_FILENAME: Final = "config.json"
DEFAULT_PLAYLISTS_FILENAME: Final = "playlists.txt"
SUPPORTED_CONFIG_FORMATS: Final = SUPPORTED_FORMATS


@dataclass(frozen=True, slots=True)
class SpotifySettings:
    """Credentials for the Spotify Web API (Client Credentials flow)."""

    client_id: str = ""
    client_secret: str = ""


@dataclass(frozen=True, slots=True)
class AppSettings:
    """Validated runtime configuration."""

    music_directory: Path = Path("./Music")
    download_format: str = "mp3"
    workers: int = 8
    max_search_results: int = 10
    minimum_score: int = 70
    overwrite: bool = False
    spotify: SpotifySettings = field(default_factory=SpotifySettings)
    duration_tolerance: int = 5

    def to_dict(self) -> dict[str, Any]:
        values = asdict(self)
        values["music_directory"] = str(self.music_directory)
        values["spotify"] = {
            "client_id": self.spotify.client_id,
            "client_secret": self.spotify.client_secret,
        }
        return values


class ConfigRepository:
    """Load and persist project-local configuration without mutating state."""

    def __init__(self, config_path: Path, playlists_path: Path) -> None:
        self.config_path = config_path
        self.playlists_path = playlists_path

    @classmethod
    def in_directory(cls, directory: Path) -> "ConfigRepository":
        """Return a repository bound to the conventional files in *directory*."""
        return cls(
            directory / DEFAULT_CONFIG_FILENAME,
            directory / DEFAULT_PLAYLISTS_FILENAME,
        )

    def load(self) -> AppSettings:
        """Return the validated settings, creating a default file when missing."""
        if not self.config_path.exists():
            self._write_default()
        try:
            raw = json.loads(self.config_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise ConfigError(
                f"Cannot read {self.config_path}: {error}",
                path=self.config_path,
            ) from error
        return self._validate(raw)

    def playlist_urls(self) -> list[str]:
        """Return the non-empty, non-comment lines from ``playlists.txt``."""
        if not self.playlists_path.exists():
            self.playlists_path.parent.mkdir(parents=True, exist_ok=True)
            self.playlists_path.write_text(
                "# One source URL per line. Lines starting with # are ignored.\n"
                "# Examples:\n"
                "#   https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M\n"
                "#   sources/rock.csv\n",
                encoding="utf-8",
            )
        try:
            lines = self.playlists_path.read_text(encoding="utf-8").splitlines()
        except OSError as error:
            raise ConfigError(
                f"Cannot read {self.playlists_path}: {error}",
                path=self.playlists_path,
            ) from error
        return [
            stripped
            for line in lines
            if (stripped := line.strip()) and not stripped.startswith("#")
        ]

    def save(self, settings: AppSettings) -> None:
        """Persist *settings* back to ``config.json``."""
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        payload = settings.to_dict()
        self.config_path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    def _write_default(self) -> None:
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        payload = AppSettings().to_dict()
        self.config_path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    def _validate(self, raw: Any) -> AppSettings:
        if not isinstance(raw, dict):
            raise ConfigError("Configuration must be a JSON object.")
        known = {f.name for f in fields(AppSettings)}
        known_nested = {"spotify"}
        unknown = set(raw) - (known | known_nested)
        if unknown:
            raise ConfigError(
                f"Unknown configuration keys: {', '.join(sorted(unknown))}.",
                path=self.config_path,
            )

        directory = raw.get("music_directory", "./Music")
        audio_format = raw.get("download_format", "mp3")
        workers = raw.get("workers", 8)
        max_results = raw.get("max_search_results", 10)
        minimum_score = raw.get("minimum_score", 70)
        overwrite = raw.get("overwrite", False)
        duration_tolerance = raw.get("duration_tolerance", 5)

        if not isinstance(directory, str) or not directory.strip():
            raise ConfigError("music_directory must be a non-empty string.", path=self.config_path)
        if audio_format not in SUPPORTED_CONFIG_FORMATS:
            raise ConfigError(
                f"download_format must be one of: {', '.join(sorted(SUPPORTED_CONFIG_FORMATS))}.",
                path=self.config_path,
            )
        if not self._is_positive_int(workers):
            raise ConfigError("workers must be a positive integer.", path=self.config_path)
        if not self._is_positive_int(max_results):
            raise ConfigError(
                "max_search_results must be a positive integer.",
                path=self.config_path,
            )
        if not isinstance(minimum_score, int) or isinstance(minimum_score, bool):
            raise ConfigError("minimum_score must be an integer.", path=self.config_path)
        if not isinstance(overwrite, bool):
            raise ConfigError("overwrite must be true or false.", path=self.config_path)
        if not self._is_non_negative_int(duration_tolerance):
            raise ConfigError(
                "duration_tolerance must be a non-negative integer.",
                path=self.config_path,
            )

        music_path = Path(directory).expanduser()
        if not music_path.is_absolute():
            music_path = (self.config_path.parent / music_path).resolve()

        spotify = self._validate_spotify(raw.get("spotify", {}))
        return AppSettings(
            music_directory=music_path,
            download_format=audio_format,
            workers=int(workers),
            max_search_results=int(max_results),
            minimum_score=int(minimum_score),
            overwrite=overwrite,
            spotify=spotify,
            duration_tolerance=int(duration_tolerance),
        )

    def _validate_spotify(self, raw: Any) -> SpotifySettings:
        if raw in (None, {}):
            return SpotifySettings()
        if not isinstance(raw, dict):
            raise ConfigError("spotify must be an object.", path=self.config_path)
        client_id = raw.get("client_id", "")
        client_secret = raw.get("client_secret", "")
        unknown = set(raw) - {"client_id", "client_secret"}
        if unknown:
            raise ConfigError(
                f"Unknown spotify keys: {', '.join(sorted(unknown))}.",
                path=self.config_path,
            )
        if not isinstance(client_id, str) or not isinstance(client_secret, str):
            raise ConfigError(
                "spotify.client_id and spotify.client_secret must be strings.",
                path=self.config_path,
            )
        return SpotifySettings(client_id=client_id, client_secret=client_secret)

    @staticmethod
    def _is_positive_int(value: Any) -> bool:
        return isinstance(value, int) and not isinstance(value, bool) and value >= 1

    @staticmethod
    def _is_non_negative_int(value: Any) -> bool:
        return isinstance(value, int) and not isinstance(value, bool) and value >= 0
