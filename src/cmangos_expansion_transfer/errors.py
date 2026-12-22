class TransferError(Exception):
    """Base class for expected tool failures."""

    exit_code = 1


class ConfigError(TransferError):
    """The configuration is missing, malformed or invalid."""

    exit_code = 2


class ValidationError(TransferError):
    """The source or target failed validation."""

    exit_code = 3


class DbError(ValidationError):
    """A database client or query failed."""


class DbcError(ValidationError):
    """A DBC file is missing or malformed."""
