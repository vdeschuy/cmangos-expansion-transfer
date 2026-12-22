from __future__ import annotations

from dataclasses import dataclass

from ..config import StackConfig
from ..db import DatabaseClient
from ..errors import ValidationError
from ..expansion import Expansion

# Each expansion's database project writes its own label into db_version.version: "Classic DB ...", "TBC-DB ...", "WoTLKDB ...".
# Only the prefix is matched, so a trailing version number is fine.
WORLD_PREFIXES = {Expansion.CLASSIC: "Classic DB", Expansion.TBC: "TBC-DB", Expansion.WOTLK: "WoTLKDB"}

COLUMNS_QUERY = """SELECT COLUMN_NAME
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = DATABASE()
  AND TABLE_NAME = '{table}'"""

WORLD_ROW_QUERY = """SELECT COALESCE(version, ''), COALESCE(creature_ai_version, '')
FROM db_version
LIMIT 1"""


@dataclass(frozen=True)
class VersionExpectations:
    """The revisions the core tree says each database should have.

    Each ``*_required`` value is the ``required_<update>`` column added by the newest SQL update in that folder: ``character_db_version`` for characters,
    ``realmd_db_version`` for realmd, and ``db_version`` for mangos.
    ``world_prefix`` is the start of the ``db_version.version`` string.
    """

    expansion: Expansion
    world_prefix: str
    characters_required: str
    realmd_required: str
    world_required: str


@dataclass(frozen=True)
class SchemaVersions:
    """What each database reports about its own schema."""

    world_version: str
    creature_ai_version: str
    characters_columns: frozenset[str]
    realmd_columns: frozenset[str]
    world_columns: frozenset[str]


def determine_version_expectations(stack: StackConfig) -> VersionExpectations:
    """Derive the expected revisions from the stack's core tree."""
    return VersionExpectations(
        expansion=stack.expansion,
        world_prefix=WORLD_PREFIXES[stack.expansion],
        characters_required=_required_column(stack, "characters"),
        realmd_required=_required_column(stack, "realmd"),
        world_required=_required_column(stack, "mangos"),
    )


def read_versions(client: DatabaseClient, stack: StackConfig) -> SchemaVersions:
    """Read the version tables of the three databases in one stack."""
    characters_columns = _read_columns(client, stack.characters_db, "character_db_version")
    realmd_columns = _read_columns(client, stack.realmd_db, "realmd_db_version")
    world_columns = _read_columns(client, stack.world_db, "db_version")

    world_rows = client.query(stack.world_db, WORLD_ROW_QUERY)
    world_version, creature_ai_version = world_rows[0] if world_rows else ("", "")
    return SchemaVersions(
        world_version=world_version,
        creature_ai_version=creature_ai_version,
        characters_columns=characters_columns,
        realmd_columns=realmd_columns,
        world_columns=world_columns,
    )


def require_current_versions(versions: SchemaVersions, version_expectations: VersionExpectations) -> None:
    """Raise ValidationError on the first schema mismatch."""
    _require_column_present(version_expectations.expansion, "characters", version_expectations.characters_required, versions.characters_columns)
    _require_column_present(version_expectations.expansion, "realmd", version_expectations.realmd_required, versions.realmd_columns)
    _require_column_present(version_expectations.expansion, "world", version_expectations.world_required, versions.world_columns)

    if not versions.world_version.startswith(version_expectations.world_prefix):
        raise ValidationError(f"{version_expectations.expansion}.world: expected a version starting with {version_expectations.world_prefix!r}, found {versions.world_version!r}")


def _required_column(stack: StackConfig, updates_folder: str) -> str:
    updates_dir = stack.core_path / "sql" / "updates" / updates_folder
    update_files = sorted(updates_dir.glob("*.sql"))
    if not update_files:
        raise ValidationError(f"{stack.expansion}: no SQL updates in {updates_dir}")
    latest = update_files[-1]
    return f"required_{latest.stem}"


def _read_columns(client: DatabaseClient, database: str, table: str) -> frozenset[str]:
    rows = client.query(database, COLUMNS_QUERY.format(table=table))
    return frozenset(row[0] for row in rows)


def _require_column_present(expansion: Expansion, label: str, required: str, columns: frozenset[str]) -> None:
    found = _newest_required_column(columns)
    if found == required:
        return
    raise ValidationError(f"{expansion}.{label}: expected {required}, found {found or 'no required column'}")


def _newest_required_column(columns: frozenset[str]) -> str:
    names = sorted(name for name in columns if name.startswith("required_"))
    return names[-1] if names else ""
