"""Configuration-related exceptions."""


class ConfigError(Exception):
    """Base exception for configuration errors."""


class ValidationError(ConfigError):
    """Raised when configuration validation fails."""

    def __init__(self, field: str, message: str, value: str | None = None):
        self.field = field
        self.value = value
        super().__init__(f"Validation failed for {field}: {message}")


class MissingConfigError(ConfigError):
    """Raised when required configuration is missing."""


class InvalidConfigFileError(ConfigError):
    """Raised when configuration file is invalid."""
