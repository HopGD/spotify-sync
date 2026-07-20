"""Configuration and playlist-file persistence."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .exceptions import ConfigError
from .models import AppConfig, SUPPORTED_FORMATS

DEFAULT_CONFIG_FILENAME = "config.json"
DEFAULT_PLAYLISTS_FILENAME = "playlists.txt"


class ConfigRepository:
    """Load project-local configuration without caching mutable process state."""

    def __init__(self, config_path: Path, playlists_path: Path) -> None:
        self.config_path = config_path
        self.playlists_path = playlists_path

    @classmethod
    def in_directory(cls, directory: Path) -> "ConfigRepository":
        """Build a repository using conventional files in *directory*."""
        return cls(directory / DEFAULT_CONFIG_FILENAME, directory / DEFAULT_PLAYLISTS_FILENAME)

    def load(self) -> AppConfig:
        """Create the default file when needed, then load and validate it."""
        if not self.config_path.exists():
            self._write_default_config()
        try:
            raw = json.loads(self.config_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise ConfigError(f"Cannot read {self.config_path}: {error}") from error
        return self._validate(raw)

    def playlist_urls(self) -> list[str]:
        """Return non-empty, non-comment playlist entries."""
        if not self.playlists_path.exists():
            self.playlists_path.parent.mkdir(parents=True, exist_ok=True)
            self.playlists_path.write_text(
                "# Add one Spotify playlist URL per line.\n", encoding="utf-8"
            )
        try:
            lines = self.playlists_path.read_text(encoding="utf-8").splitlines()
        except OSError as error:
            raise ConfigError(f"Cannot read {self.playlists_path}: {error}") from error
        return [line.strip() for line in lines if line.strip() and not line.lstrip().startswith("#")]

    def _write_default_config(self) -> None:
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        default = asdict(AppConfig())
        default["music_directory"] = str(default["music_directory"])
        self.config_path.write_text(json.dumps(default, indent=2) + "\n", encoding="utf-8")

    def _validate(self, raw: Any) -> AppConfig:
        if not isinstance(raw, dict):
            raise ConfigError("Configuration must be a JSON object.")
        expected = {"music_directory", "download_format", "threads", "overwrite"}
        unknown = set(raw) - expected
        if unknown:
            raise ConfigError(f"Unknown configuration values: {', '.join(sorted(unknown))}.")
        directory = raw.get("music_directory", "./Music")
        audio_format = raw.get("download_format", "mp3")
        threads = raw.get("threads", 4)
        overwrite = raw.get("overwrite", False)
        if not isinstance(directory, str) or not directory.strip():
            raise ConfigError("music_directory must be a non-empty string.")
        if audio_format not in SUPPORTED_FORMATS:
            raise ConfigError(f"download_format must be one of: {', '.join(sorted(SUPPORTED_FORMATS))}.")
        if not isinstance(threads, int) or isinstance(threads, bool) or threads < 1:
            raise ConfigError("threads must be a positive integer.")
        if not isinstance(overwrite, bool):
            raise ConfigError("overwrite must be true or false.")
        path = Path(directory).expanduser()
        if not path.is_absolute():
            path = (self.config_path.parent / path).resolve()
        return AppConfig(path, audio_format, threads, overwrite)
