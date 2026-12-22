from __future__ import annotations

import tomllib
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any

from .errors import ConfigError
from .expansion import Expansion


@dataclass(frozen=True)
class StackConfig:
    """One expansion stack described by the configuration."""

    expansion: Expansion
    host: str
    port: int
    user: str
    password: str = field(repr=False)
    characters_db: str
    world_db: str
    realmd_db: str
    core_path: Path
    dbc_path: Path


STACK_KEYS = tuple(field.name for field in fields(StackConfig))


@dataclass(frozen=True)
class Config:
    """The source and target stacks, and the client programs both use."""

    source: StackConfig
    target: StackConfig
    mysql_client: str | None = None
    mysql_dump_client: str | None = None


@dataclass(frozen=True)
class SectionOrigin:
    """The config file and section a value came from."""

    config_path: Path
    section_name: str

    @property
    def location(self) -> str:
        """Where the value sits, as shown in error messages."""
        return f"{self.config_path}: {self.section_name}"

    @property
    def config_dir(self) -> Path:
        """The folder that holds the config file."""
        return self.config_path.parent


def load_config(config_path: Path) -> Config:
    """Read and validate the TOML file at *config_path*."""
    config_path = Path(config_path).expanduser()
    try:
        config_text = config_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ConfigError(f"{config_path}: cannot read config: {exc}") from exc
    try:
        config_dict = tomllib.loads(config_text)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{config_path}: invalid TOML: {exc}") from exc
    return build_config(config_dict, config_path)


def build_config(config_dict: Any, config_path: Path) -> Config:
    """Return a Config from a parsed TOML table, refusing a bad one.""" 
    if not isinstance(config_dict, dict):
        raise ConfigError(f"{config_path}: config root must be a table")

    unknown_sections = sorted(set(config_dict) - {"source", "target", "mysql_client", "mysql_dump_client"})
    if unknown_sections:
        raise ConfigError(f"{config_path}: unknown section '{unknown_sections[0]}'")

    for section_name in ("source", "target"):
        if section_name not in config_dict:
            raise ConfigError(f"{config_path}: missing section '{section_name}'")

    return Config(
        source=_parse_stack(config_dict["source"], SectionOrigin(config_path, "source")), 
        target=_parse_stack(config_dict["target"], SectionOrigin(config_path, "target")),
        mysql_client=_optional_client_path(config_dict.get("mysql_client"), "mysql_client", config_path),
        mysql_dump_client=_optional_client_path(config_dict.get("mysql_dump_client"), "mysql_dump_client", config_path),
    )


def _parse_stack(section_data: Any, origin: SectionOrigin) -> StackConfig:
    """Validate one [source] or [target] section."""
    if not isinstance(section_data, dict):
        raise ConfigError(f"{origin.location} must be a table")

    unknown_keys = sorted(set(section_data) - set(STACK_KEYS))
    if unknown_keys:
        raise ConfigError(f"{origin.location}.{unknown_keys[0]} is unknown")

    for key in STACK_KEYS:
        if key not in section_data:
            raise ConfigError(f"{origin.location}.{key} is missing")

    def field_text(key_name: str, may_be_empty: bool = False) -> str:
        return _require_text(section_data[key_name], key_name, origin, may_be_empty)

    def field_path(key_name: str) -> Path:
        return _path(section_data[key_name], key_name, origin)

    return StackConfig(
        expansion=_require_expansion(field_text("expansion"), origin),
        host=field_text("host"),
        port=_require_port(section_data["port"], origin),
        user=field_text("user"),
        password=field_text("password", may_be_empty=True),
        characters_db=field_text("characters_db"),
        world_db=field_text("world_db"),
        realmd_db=field_text("realmd_db"),
        core_path=field_path("core_path"),
        dbc_path=field_path("dbc_path"),
    )


def _require_expansion(raw_value: str, origin: SectionOrigin) -> Expansion:
    try:
        return Expansion(raw_value)
    except ValueError as exc:
        allowed_expansions = ", ".join(expansion.value for expansion in Expansion)
        raise ConfigError(f"{origin.location}.expansion must be one of {allowed_expansions}") from exc


def _require_port(raw_value: Any, origin: SectionOrigin) -> int:
    if type(raw_value) is not int or not 1 <= raw_value <= 65535:
        raise ConfigError(f"{origin.location}.port must be an integer between 1 and 65535")
    return raw_value


def _optional_client_path(raw_value: Any, key_name: str, config_path: Path) -> str | None:
    if raw_value is None:
        return None
    if not isinstance(raw_value, str):
        raise ConfigError(f"{config_path}: {key_name} must be a string")
    return raw_value.strip() or None


def _require_text(raw_value: Any, key_name: str, origin: SectionOrigin, may_be_empty: bool = False,) -> str:
    """Return a text value, or raise when it is missing or mistyped."""
    if not isinstance(raw_value, str):
        raise ConfigError(f"{origin.location}.{key_name} must be a string")
    if not may_be_empty and not raw_value:
        raise ConfigError(f"{origin.location}.{key_name} must not be empty")
    return raw_value


def _path(raw_value: Any, key_name: str, origin: SectionOrigin) -> Path:
    path_value = Path(_require_text(raw_value, key_name, origin)).expanduser()
    if path_value.is_absolute():
        return path_value
    return origin.config_dir / path_value
