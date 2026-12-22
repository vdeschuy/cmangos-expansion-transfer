from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from ..db import DatabaseClient, sql_text_literal
from ..errors import ValidationError
from ..plan.decisions import RowToWrite
from .target_identifiers import TargetIdentifiers, apply_identifiers

# The tables whose rows other rows point at come first; the rest follow alphabetically.
WRITE_TABLE_ORDER = (
    "characters",
    "character_pet",
    "character_pet_declinedname",
    "pet_aura",
    "pet_spell",
    "pet_spell_cooldown",
    "item_instance",
    "item_text",
)


@dataclass(frozen=True)
class WritePlan:
    """The statements of one copy, with the identifiers they use and the rows per table."""

    statements: tuple[str, ...]
    target_identifiers: TargetIdentifiers
    rows_by_table: dict[str, int]


def build_write_plan(rows: Iterable[RowToWrite], target_identifiers: TargetIdentifiers) -> WritePlan:
    """Turn the planned rows into insert statements, in write order."""
    rows_by_table: dict[str, list[RowToWrite]] = {}
    for row in rows:
        rows_by_table.setdefault(row.table_name, []).append(apply_identifiers(row, target_identifiers))
    statements: list[str] = []
    row_counts: dict[str, int] = {}
    for table_name in _write_order(rows_by_table):
        table_rows = rows_by_table[table_name]
        row_counts[table_name] = len(table_rows)
        statements.extend(render_insert(row) for row in table_rows)
    return WritePlan(statements=tuple(statements), target_identifiers=target_identifiers, rows_by_table=row_counts)


def render_insert(row: RowToWrite) -> str:
    """Render one row as an INSERT, quoting identifiers and encoding every value."""
    if not row.columns:
        raise ValidationError(f"{row.table_name}: a written row has no columns")
    column_names = ", ".join(f"`{column_name}`" for column_name in row.columns)
    values = ", ".join(_sql_value(value) for value in row.columns.values())
    return f"INSERT INTO `{row.table_name}` ({column_names}) VALUES ({values});"


def require_transactional_engines(table_engines: dict[str, str], written_tables: Iterable[str]) -> None:
    """Refuse a written table that is missing or is not InnoDB, which cannot roll back."""
    for table_name in sorted(set(written_tables)):
        engine = table_engines.get(table_name)
        if engine is None:
            raise ValidationError(f"{table_name}: the target characters database has no such table")
        if engine != "InnoDB":
            raise ValidationError(f"{table_name}: the table is {engine}, so a failed write could not be rolled back")


def write_character(target_client: DatabaseClient, characters_db: str, write_plan: WritePlan) -> None:
    """Run the inserts in one transaction and prove that the character arrived."""
    script = "START TRANSACTION;\n" + "\n".join(write_plan.statements) + "\nCOMMIT;\n"
    target_client.execute_script(characters_db, script)
    require_committed_character(target_client, characters_db, write_plan.target_identifiers.character)


def require_committed_character(target_client: DatabaseClient, characters_db: str, character_guid: int) -> None:
    """Raise when the committed character is not in the target characters table."""
    rows = target_client.query(characters_db, f"SELECT guid FROM characters WHERE guid = {int(character_guid)}")
    if not rows:
        raise ValidationError(f"{character_guid}: the copied character is not in the target after the commit")


def _write_order(rows_by_table: dict[str, list[RowToWrite]]) -> tuple[str, ...]:
    first = [table_name for table_name in WRITE_TABLE_ORDER if table_name in rows_by_table]
    return tuple(first + sorted(set(rows_by_table) - set(first)))


def _sql_value(value) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, bytes):
        return f"X'{value.hex()}'"
    return sql_text_literal(value)
