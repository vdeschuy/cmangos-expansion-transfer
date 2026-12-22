from __future__ import annotations

from pathlib import Path

from ..errors import ConfigError


def require_absent(path: Path) -> None:
    """Refuse a path that already holds a file."""
    path = Path(path)
    if path.exists():
        raise ConfigError(f"{path}: file already exists; refusing to overwrite it")


def require_parent_directory(path: Path) -> None:
    """Refuse a path whose directory does not exist."""
    path = Path(path)
    if not path.parent.is_dir():
        raise ConfigError(f"{path.parent}: the directory does not exist")
