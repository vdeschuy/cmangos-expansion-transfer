from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from ..db import ColumnType, DatabaseClient, read_column_types_by_table, read_existing_tables, read_table_rows, read_table_rows_for_ids, sql_text_literal
from .rows import (
    ROW_CLASS_BY_TABLE,
    CharacterAccountDataRow,
    CharacterActionRow,
    CharacterAuraRow,
    CharacterDeclinednameRow,
    CharacterGiftsRow,
    CharacterInventoryRow,
    CharacterPetDeclinednameRow,
    CharacterPetRow,
    CharacterQueststatusDailyRow,
    CharacterQueststatusMonthlyRow,
    CharacterQueststatusRow,
    CharacterQueststatusWeeklyRow,
    CharacterReputationRow,
    CharacterSkillsRow,
    CharacterSpellCooldownRow,
    CharacterSpellRow,
    CharactersRow,
    ItemInstanceRow,
    ItemLootRow,
    ItemTextRow,
    PetAuraRow,
    PetSpellCooldownRow,
    PetSpellRow,
)
from ..errors import ValidationError

CHARACTER_SUMMARY_QUERY = """SELECT guid, name, account, level, race, class, online
FROM characters
WHERE name = {name_literal}"""

# Child tables read by the character GUID whose rows carry content IDs to resolve.
CHARACTER_GUID_KEYED_TABLES = (
    "character_action",
    "character_aura",
    "character_account_data",
    "character_declinedname",
    "character_gifts",
    "character_queststatus",
    "character_queststatus_daily",
    "character_queststatus_weekly",
    "character_queststatus_monthly",
    "character_reputation",
    "character_skills",
    "character_spell",
    "character_spell_cooldown",
    "character_inventory",
)

# Child tables read by the owning character, with the key column that holds its GUID.
OWNER_KEYED_TABLES = (
    ("item_instance", "owner_guid"),
    ("item_loot", "owner_guid"),
    ("character_pet", "owner"),
    ("character_pet_declinedname", "owner"),
)

# Pet child tables, read by the pet IDs found in character_pet.
PET_CHILD_TABLES = (
    "pet_aura",
    "pet_spell",
    "pet_spell_cooldown",
)

# Every table the plan reads or writes for the character, in report order. The hearth is written from the start location rather than read.
PLANNED_TABLES = ("characters", "character_homebind", *CHARACTER_GUID_KEYED_TABLES, *(table_name for table_name, _ in OWNER_KEYED_TABLES), *PET_CHILD_TABLES, "item_text")

# Every table whose `quest` column points into quest_template.
QUEST_STATUS_TABLES = (
    "character_queststatus",
    "character_queststatus_daily",
    "character_queststatus_weekly",
    "character_queststatus_monthly",
)

# The field each child table is read into, so a rule asks for `source.spells`, not a table name.
CHILD_TABLE_FIELDS = {
    "character_action": "actions",
    "character_aura": "auras",
    "character_account_data": "account_data",
    "character_declinedname": "declined_names",
    "character_gifts": "gifts",
    "character_queststatus": "quest_statuses",
    "character_queststatus_daily": "quest_statuses_daily",
    "character_queststatus_weekly": "quest_statuses_weekly",
    "character_queststatus_monthly": "quest_statuses_monthly",
    "character_reputation": "reputations",
    "character_skills": "skills",
    "character_spell": "spells",
    "character_spell_cooldown": "spell_cooldowns",
    "character_inventory": "inventory",
    "item_instance": "items",
    "item_loot": "item_loot",
    "character_pet": "pets",
    "character_pet_declinedname": "pet_declined_names",
    "pet_aura": "pet_auras",
    "pet_spell": "pet_spells",
    "pet_spell_cooldown": "pet_cooldowns",
    "item_text": "item_text",
}


@dataclass(frozen=True)
class CharacterSummary:
    """The character fields needed to check eligibility."""

    guid: int
    name: str
    account: int
    level: int
    race: int
    class_id: int
    online: bool


def read_character_summary(client: DatabaseClient, characters_db: str, character_name: str) -> CharacterSummary:
    """Return the character whose name matches, ignoring case, or raise ValidationError."""
    rows = client.query(characters_db, CHARACTER_SUMMARY_QUERY.format(name_literal=sql_text_literal(character_name)))
    if not rows:
        raise ValidationError(f"no character named {character_name!r}")
    if len(rows) > 1:
        matched_names = ", ".join(row[1] for row in rows)
        raise ValidationError(f"more than one character matches {character_name!r}: {matched_names}")
    guid, name, account, level, race, class_id, online = rows[0]
    return CharacterSummary(
        guid=int(guid),
        name=name,
        account=int(account),
        level=int(level),
        race=int(race),
        class_id=int(class_id),
        online=bool(int(online)),
    )


@dataclass(frozen=True)
class SourceCharacter:
    """One character row and the child rows a plan must resolve, each as a named field."""

    summary: CharacterSummary
    character: CharactersRow | None = None
    actions: tuple[CharacterActionRow, ...] = ()
    auras: tuple[CharacterAuraRow, ...] = ()
    account_data: tuple[CharacterAccountDataRow, ...] = ()
    declined_names: tuple[CharacterDeclinednameRow, ...] = ()
    gifts: tuple[CharacterGiftsRow, ...] = ()
    quest_statuses: tuple[CharacterQueststatusRow, ...] = ()
    quest_statuses_daily: tuple[CharacterQueststatusDailyRow, ...] = ()
    quest_statuses_weekly: tuple[CharacterQueststatusWeeklyRow, ...] = ()
    quest_statuses_monthly: tuple[CharacterQueststatusMonthlyRow, ...] = ()
    reputations: tuple[CharacterReputationRow, ...] = ()
    skills: tuple[CharacterSkillsRow, ...] = ()
    spells: tuple[CharacterSpellRow, ...] = ()
    spell_cooldowns: tuple[CharacterSpellCooldownRow, ...] = ()
    inventory: tuple[CharacterInventoryRow, ...] = ()
    items: tuple[ItemInstanceRow, ...] = ()
    item_loot: tuple[ItemLootRow, ...] = ()
    pets: tuple[CharacterPetRow, ...] = ()
    pet_declined_names: tuple[CharacterPetDeclinednameRow, ...] = ()
    pet_auras: tuple[PetAuraRow, ...] = ()
    pet_spells: tuple[PetSpellRow, ...] = ()
    pet_cooldowns: tuple[PetSpellCooldownRow, ...] = ()
    item_text: tuple[ItemTextRow, ...] = ()
    # Table names that exist in the source database; None when unknown (test fixtures), so only target tables filter the plan.
    existing_tables: frozenset[str] | None = None

    @classmethod
    def from_tables(
        cls,
        summary: CharacterSummary,
        character_row: dict[str, str],
        child_rows_by_table: dict[str, tuple[dict[str, str], ...]],
        column_types_by_table: dict[str, dict[str, ColumnType]] | None = None,
        existing_tables: frozenset[str] | None = None,
    ) -> "SourceCharacter":
        """Build the character from raw tables, converting each row with its declared types."""
        column_types_by_table = column_types_by_table or {}

        def typed_columns(table_name: str):
            column_types = column_types_by_table.get(table_name, {})
            column_type_names = {column_name: column_type.data_type for column_name, column_type in column_types.items()}
            nullable_columns = frozenset(column_name for column_name, column_type in column_types.items() if column_type.is_nullable)
            return column_type_names, nullable_columns

        def build_rows(table_name: str):
            row_class = ROW_CLASS_BY_TABLE[table_name]
            column_type_names, nullable_columns = typed_columns(table_name)
            return tuple(
                row_class.from_values(dict(row), column_type_names, nullable_columns) for row in child_rows_by_table.get(table_name, ())
            )

        fields = {field_name: build_rows(table_name) for table_name, field_name in CHILD_TABLE_FIELDS.items()}
        character = None
        if character_row:
            column_type_names, nullable_columns = typed_columns("characters")
            character = ROW_CLASS_BY_TABLE["characters"].from_values(dict(character_row), column_type_names, nullable_columns)
        return cls(summary=summary, character=character, existing_tables=existing_tables, **fields)

def read_source_character(client: DatabaseClient, characters_db: str, summary: CharacterSummary) -> SourceCharacter:
    """Read the character row and the child tables the source schema has."""
    character_row_result = read_table_rows(client, characters_db, "characters", "guid", summary.guid)
    if not character_row_result:
        raise ValidationError(f"{summary.name}: the character row is missing at GUID {summary.guid}")
    existing_tables = read_existing_tables(client, characters_db, PLANNED_TABLES)
    character_child_rows_by_table = {
        table_name: _read_table_rows_if_present(client, characters_db, table_name, "guid", summary.guid, existing_tables)
        for table_name in CHARACTER_GUID_KEYED_TABLES
    }
    for table_name, key_column in OWNER_KEYED_TABLES:
        character_child_rows_by_table[table_name] = _read_table_rows_if_present(client, characters_db, table_name, key_column, summary.guid, existing_tables)
    pet_ids = {int(pet["id"]) for pet in character_child_rows_by_table["character_pet"]}
    for table_name in PET_CHILD_TABLES:
        character_child_rows_by_table[table_name] = _read_table_rows_for_ids_if_present(client, characters_db, table_name, "guid", pet_ids, existing_tables)
    item_text_ids = {
        int(item["itemTextId"])
        for item in character_child_rows_by_table["item_instance"]
        if int(item.get("itemTextId", "0")) != 0
    }
    character_child_rows_by_table["item_text"] = _read_table_rows_for_ids_if_present(client, characters_db, "item_text", "id", item_text_ids, existing_tables)
    present_child_tables = [table_name for table_name in character_child_rows_by_table if table_name in existing_tables]
    column_types_by_table = read_column_types_by_table(client, characters_db, [*present_child_tables, "characters"])
    return SourceCharacter.from_tables(
        summary,
        character_row_result[0],
        character_child_rows_by_table,
        column_types_by_table,
        existing_tables=existing_tables,
    )


def _read_table_rows_if_present(
    client: DatabaseClient,
    characters_db: str,
    table_name: str,
    key_column: str,
    key_value: int,
    existing_tables: frozenset[str],
) -> tuple[dict[str, str], ...]:
    """Return one table's rows, or an empty tuple when the source schema lacks the table."""
    if table_name not in existing_tables:
        return ()
    return read_table_rows(client, characters_db, table_name, key_column, key_value)


def _read_table_rows_for_ids_if_present(
    client: DatabaseClient,
    characters_db: str,
    table_name: str,
    key_column: str,
    key_values: Iterable[int],
    existing_tables: frozenset[str],
) -> tuple[dict[str, str], ...]:
    """Return the rows matching the given keys, or an empty tuple when the source schema lacks the table."""
    if table_name not in existing_tables:
        return ()
    return read_table_rows_for_ids(client, characters_db, table_name, key_column, key_values)
