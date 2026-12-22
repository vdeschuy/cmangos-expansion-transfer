from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from ..db import DatabaseClient
from ..errors import ValidationError
from ..plan.decisions import RowToWrite

CHARACTER = "character"
ITEM = "item"
ITEM_TEXT = "item_text"
PET = "pet"
GUID = "guid"


@dataclass(frozen=True)
class IdentifierColumn:
    """One column that holds an identifier the copy allocates.

    ``only_if_known`` marks a column that may hold a reference outside the copy:
    such a value is rewritten only when it names an identifier the copy owns.
    """

    table_name: str
    column_name: str
    space: str
    only_if_known: bool = False


IDENTIFIER_COLUMNS = (
    IdentifierColumn("characters", GUID, CHARACTER),
    IdentifierColumn("character_account_data", GUID, CHARACTER),
    IdentifierColumn("character_action", GUID, CHARACTER),
    IdentifierColumn("character_aura", GUID, CHARACTER),
    IdentifierColumn("character_declinedname", GUID, CHARACTER),
    IdentifierColumn("character_gifts", GUID, CHARACTER),
    IdentifierColumn("character_homebind", GUID, CHARACTER),
    IdentifierColumn("character_inventory", GUID, CHARACTER),
    IdentifierColumn("character_queststatus", GUID, CHARACTER),
    IdentifierColumn("character_queststatus_daily", GUID, CHARACTER),
    IdentifierColumn("character_queststatus_monthly", GUID, CHARACTER),
    IdentifierColumn("character_queststatus_weekly", GUID, CHARACTER),
    IdentifierColumn("character_reputation", GUID, CHARACTER),
    IdentifierColumn("character_skills", GUID, CHARACTER),
    IdentifierColumn("character_spell", GUID, CHARACTER),
    IdentifierColumn("character_spell_cooldown", GUID, CHARACTER),
    IdentifierColumn("character_gifts", "item_guid", ITEM),
    IdentifierColumn("character_inventory", "item", ITEM),
    IdentifierColumn("character_inventory", "bag", ITEM),
    IdentifierColumn("character_pet", "id", PET),
    IdentifierColumn("character_pet", "owner", CHARACTER),
    IdentifierColumn("character_pet_declinedname", "id", PET),
    IdentifierColumn("character_pet_declinedname", "owner", CHARACTER),
    IdentifierColumn("character_aura", "caster_guid", CHARACTER, only_if_known=True),
    IdentifierColumn("character_aura", "item_guid", ITEM, only_if_known=True),
    IdentifierColumn("item_instance", GUID, ITEM),
    IdentifierColumn("item_instance", "owner_guid", CHARACTER),
    IdentifierColumn("item_instance", "itemTextId", ITEM_TEXT),
    IdentifierColumn("item_loot", GUID, ITEM),
    IdentifierColumn("item_loot", "owner_guid", CHARACTER),
    IdentifierColumn("item_text", "id", ITEM_TEXT),
    IdentifierColumn("pet_aura", GUID, PET),
    IdentifierColumn("pet_spell", GUID, PET),
    IdentifierColumn("pet_spell_cooldown", GUID, PET),
)


def _columns_by_table(columns: tuple[IdentifierColumn, ...]) -> dict[str, tuple[IdentifierColumn, ...]]:
    grouped: dict[str, list[IdentifierColumn]] = {}
    for column in columns:
        grouped.setdefault(column.table_name, []).append(column)
    return {table_name: tuple(table_columns) for table_name, table_columns in grouped.items()}


IDENTIFIER_COLUMNS_BY_TABLE = _columns_by_table(IDENTIFIER_COLUMNS)


@dataclass(frozen=True)
class TargetIdentifiers:
    """The identifiers the copy creates in the target, keyed by source identifier."""

    source_guid: int
    character: int
    items: dict[int, int]
    item_texts: dict[int, int]
    pets: dict[int, int]

    def mapping_for(self, space: str) -> dict[int, int]:
        if space == CHARACTER:
            return {self.source_guid: self.character}
        if space == ITEM:
            return self.items
        if space == ITEM_TEXT:
            return self.item_texts
        return self.pets


def allocate_identifiers(target_client: DatabaseClient, characters_db: str, source_guid: int, rows: Iterable[RowToWrite]) -> TargetIdentifiers:
    """Hand out consecutive identifiers after the current maximum in each table."""
    item_ids = [int(row.columns[GUID]) for row in rows if row.table_name == "item_instance"]
    text_ids = [int(row.columns["id"]) for row in rows if row.table_name == "item_text"]
    pet_ids = [int(row.columns["id"]) for row in rows if row.table_name == "character_pet"]
    maximum_expressions = [
        "(SELECT COALESCE(MAX(guid), 0) FROM characters)",
        "(SELECT COALESCE(MAX(guid), 0) FROM item_instance)",
        "(SELECT COALESCE(MAX(id), 0) FROM item_text)" if text_ids else "0",
        "(SELECT COALESCE(MAX(id), 0) FROM character_pet)",
    ]
    maximums = target_client.query(characters_db, f"SELECT {', '.join(maximum_expressions)}")
    character_maximum, item_maximum, text_maximum, pet_maximum = (int(value) for value in maximums[0])
    return TargetIdentifiers(
        source_guid=source_guid,
        character=character_maximum + 1,
        items=_consecutive(item_ids, item_maximum + 1),
        item_texts=_consecutive(text_ids, text_maximum + 1),
        pets=_consecutive(pet_ids, pet_maximum + 1),
    )


def apply_identifiers(row: RowToWrite, target_identifiers: TargetIdentifiers) -> RowToWrite:
    """Return the row with every identifier column rewritten to the copy's value."""
    columns = dict(row.columns)
    for identifier_column in IDENTIFIER_COLUMNS_BY_TABLE.get(row.table_name, ()):
        column_name = identifier_column.column_name
        if column_name not in columns:
            continue
        value = columns[column_name]
        if value is None or value == "0":
            continue
        source_id = int(value)
        mapping = target_identifiers.mapping_for(identifier_column.space)
        if source_id in mapping:
            columns[column_name] = str(mapping[source_id])
        elif not identifier_column.only_if_known:
            raise ValidationError(f"{row.table_name}.{column_name}: {value} is not a known {identifier_column.space} identifier")
    return RowToWrite(row.table_name, columns)


def _consecutive(source_ids: Iterable[int], first: int) -> dict[int, int]:
    return {source_id: first + offset for offset, source_id in enumerate(sorted(set(source_ids)))}
