"""Shared fixtures and reference indexes for the rule tests."""


from cmangos_expansion_transfer.plan.character import PLANNED_TABLES, CharacterSummary, SourceCharacter

from cmangos_expansion_transfer.plan.decisions import (
    CHARACTER_ROW_RESET_NOTES,
    CHILD_TABLE_REFERENCES,
    CharacterRowTarget,
    decide_actions,
    decide_character,
    decide_character_row,
    decide_reference_rows,
    decide_skills,
    decide_cooldowns,
    decide_items,
    keep_unchanged_tables,
    decide_pets,
)

from cmangos_expansion_transfer.plan.decisions import ReferenceDecision, RowDecision, RowToWrite, record_name, resolve_reference

from cmangos_expansion_transfer.plan.content import ContentCatalog

from cmangos_expansion_transfer.expansion import Expansion
from cmangos_expansion_transfer.plan.enchantments import layout_for, translate_enchantments

from cmangos_expansion_transfer.plan.decisions import Outcome

from tests import make_catalog

from tests.typed_fixtures import inferred_column_types_by_table

from cmangos_expansion_transfer.plan.start_location import StartLocation

SUMMARY = CharacterSummary(guid=189, name="Roshkosh", account=26, level=60, race=7, class_id=4, online=False)

CLASSIC_ENCHANTMENT_LAYOUT = layout_for(Expansion.CLASSIC)
TBC_ENCHANTMENT_LAYOUT = layout_for(Expansion.TBC)

def spell_index(spell_ids: set[int], spell_names: dict[int, str]) -> ContentCatalog:
    return make_catalog(ids_by_category={"spell": frozenset(spell_ids)}, names_by_category={"spell": spell_names})

SOURCE_INDEX = make_catalog(
    ids_by_category={"spell": frozenset({10, 20, 30}), "faction": frozenset({72}), "skill": frozenset({43}), "quest": frozenset({1, 2})},
    names_by_category={"spell": {10: "Fireball", 20: "Old Name", 30: "Gone"}, "faction": {72: "Stormwind"}, "skill": {43: "Swords"}, "quest": {1: "The Den", 2: "Gone Quest"}},
)

TARGET_INDEX = make_catalog(
    ids_by_category={"spell": frozenset({10, 21}), "faction": frozenset({72}), "skill": frozenset({43}), "quest": frozenset({1})},
    names_by_category={"spell": {10: "Fireball", 21: "Old Name"}, "faction": {72: "Stormwind"}, "skill": {43: "Swords"}, "quest": {1: "The Den"}},
)

def make_source(character_child_rows_by_table) -> SourceCharacter:
    return SourceCharacter.from_tables(SUMMARY, {}, character_child_rows_by_table, inferred_column_types_by_table())

ACTION_SOURCE_INDEX = make_catalog(
    ids_by_category={"spell": frozenset({10, 20}), "item": frozenset({6948})},
    names_by_category={"spell": {10: "Fireball", 20: "Gone"}, "item": {6948: "Hearthstone"}},
)

ACTION_TARGET_INDEX = make_catalog(
    ids_by_category={"spell": frozenset({10}), "item": frozenset({6948})},
    names_by_category={"spell": {10: "Fireball"}, "item": {6948: "Hearthstone"}},
)

ITEM_SOURCE_INDEX = make_catalog(
    ids_by_category={"item": frozenset({6948, 100, 999, 500})},
    names_by_category={"item": {6948: "Hearthstone", 100: "Old Cloth", 999: "Gone", 500: "TBC Bag"}},
)

ITEM_TARGET_INDEX = make_catalog(
    ids_by_category={"item": frozenset({6948, 101})},
    names_by_category={"item": {6948: "Hearthstone", 101: "Old Cloth"}},
)

RESET_SOURCE_INDEX = make_catalog(
    ids_by_category={"item": frozenset({6948}), "enchant": frozenset({200, 300}), "random_property": frozenset({1178, 1179})},
    names_by_category={"item": {6948: "Hearthstone"}, "enchant": {}, "random_property": {1178: "of the Wolf", 1179: "of the Bear"}},
)

RESET_TARGET_INDEX = make_catalog(
    ids_by_category={"item": frozenset({6948}), "enchant": frozenset({200}), "random_property": frozenset({1179})},
    names_by_category={"item": {6948: "Hearthstone"}, "enchant": {}, "random_property": {1179: "of the Bear"}},
)

PET_SOURCE_INDEX = make_catalog(
    ids_by_category={"creature": frozenset({100, 500}), "spell": frozenset({10, 20, 30})},
    names_by_category={"creature": {100: "Boar", 500: "Wolf"}, "spell": {10: "Bite", 20: "Claw", 30: "Growl"}},
)

PET_TARGET_INDEX = make_catalog(
    ids_by_category={"creature": frozenset({100}), "spell": frozenset({10})},
    names_by_category={"creature": {100: "Boar"}, "spell": {10: "Bite"}},
)

CHARACTER_SOURCE_INDEX = make_catalog(
    ids_by_category={"item": frozenset({6948})},
    names_by_category={"item": {6948: "Hearthstone"}},
)

CHARACTER_TARGET_INDEX = make_catalog(
    ids_by_category={"item": frozenset({6948})},
    names_by_category={"item": {6948: "Hearthstone"}},
)

START_LOCATION = StartLocation(map_id="0", zone_id="1", position_x="-6240.32", position_y="331.033", position_z="382.758", orientation="0")

CHARACTER_COLUMNS = (
    "guid", "account", "name", "race", "class", "gender", "level", "xp", "money", "position_x", "position_y", "position_z",
    "map", "orientation", "taximap", "taximask", "online", "zone", "health", "power1", "power2", "power3", "power4", "power5",
    "watchedFaction", "drunk", "playerFlags", "logout_time", "is_logout_resting", "rest_bonus", "cinematic", "dungeon_difficulty",
    "resettalents_cost", "resettalents_time", "death_expire_time", "arenaPoints", "equipmentCache", "grantableLevels",
    "deleteInfos_Account", "deleteInfos_Name", "deleteDate", "at_login", "extra_flags", "ammoId", "trans_x", "trans_y",
    "trans_z", "trans_o", "transguid", "taxi_path", "fishingSteps", "actionBars", "stable_slots",
)

CHARACTER_ROW_TARGET = CharacterRowTarget(columns=CHARACTER_COLUMNS, account_id=25, start_location=START_LOCATION)

TARGET_TABLES = frozenset(table_name for table_name in PLANNED_TABLES if table_name not in ("character_declinedname", "character_pet_declinedname"))

def make_action_bar(*slots: tuple[str, str]) -> str:
    pairs = list(slots) + [("0", "0")] * (10 - len(slots))
    return " ".join(token for pair in pairs for token in pair)
