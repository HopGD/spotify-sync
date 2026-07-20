"""Domain-specific exceptions."""


class SpotifySyncError(Exception):
    """Base exception for expected application failures."""


class ConfigError(SpotifySyncError):
    """Raised when the configuration cannot be read or validated."""


class PlaylistExportError(SpotifySyncError):
    """Raised when spotDL cannot export a playlist."""
