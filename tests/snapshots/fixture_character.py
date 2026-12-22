"""A synthetic character that exercises every copy rule, for the decision snapshot."""

from __future__ import annotations

from cmangos_expansion_transfer.expansion import Expansion
from cmangos_expansion_transfer.plan.character import PLANNED_TABLES, CharacterSummary, SourceCharacter
from cmangos_expansion_transfer.plan.decisions import CharacterRowTarget, decide_character
from cmangos_expansion_transfer.plan.model import CharacterPlan, TargetAccount
from cmangos_expansion_transfer.plan.content import ContentCategory, ContentCatalog
from cmangos_expansion_transfer.plan.start_location import StartLocation
from tests.typed_fixtures import inferred_column_types_by_table

SUMMARY = CharacterSummary(guid=189, name="Fixture", account=26, level=60, race=7, class_id=4, online=False)
ACCOUNT = TargetAccount(account_id=25, username="ADMIN")
START_LOCATION = StartLocation(
    map_id="0",
    zone_id="1",
    position_x="-6240.32",
    position_y="331.033",
    position_z="382.758",
    orientation="0",
)
TALENT_SPELLS = frozenset({400})
TITLE_COLUMNS = ("knownTitles", "chosenTitle")


def enchantments_by_slot(**slots: int) -> str:
    """Return a TBC-layout enchantment string with the given slots set."""
    tokens = ["0"] * (11 * 3)
    for slot_name, enchant_id in slots.items():
        slot = int(slot_name.removeprefix("slot"))
        tokens[slot * 3] = str(enchant_id)
    return " ".join(tokens)


def pet_action_bar(*slots: tuple[int, int]) -> str:
    """Return a ten-slot pet action bar with the given (type, action) pairs."""
    pairs = list(slots) + [(0, 0)] * (10 - len(slots))
    return " ".join(str(value) for pair in pairs for value in pair)


CHARACTER_ROW = {
    "guid": "189",
    "name": "Fixture",
    "account": "26",
    "level": "60",
    "race": "7",
    "class": "4",
    "online": "1",
    "position_x": "1",
    "position_y": "2",
    "position_z": "3",
    "map": "1",
    "orientation": "4",
    "zone": "2",
    "ammoId": "1003",
    "health": "100",
    "power1": "100",
    "power2": "100",
    "power3": "100",
    "power4": "100",
    "power5": "100",
    "watchedFaction": "35",
    "deleteDate": "2020-01-01 00:00:00",
    "deleteInfos_Account": "26",
    "deleteInfos_Name": "Old",
    "equipmentCache": "cache",
    "taxi_path": "1 2",
    "taximask": "3",
    "playerFlags": "4",
    "logout_time": "5",
    "is_logout_resting": "1",
    "rest_bonus": "2",
    "cinematic": "3",
    "drunk": "4",
    "dungeon_difficulty": "1",
    "resettalents_cost": "5",
    "resettalents_time": "6",
    "grantableLevels": "7",
    "arenaPoints": "8",
    "at_login": "9",
    "extra_flags": "10",
    "trans_x": "1",
    "trans_y": "2",
    "trans_z": "3",
    "trans_o": "4",
    "transguid": "5",
    "death_expire_time": "6",
    "knownTitles": "0 0",
    "chosenTitle": "0",
}

TARGET_COLUMNS = tuple(column_name for column_name in CHARACTER_ROW if column_name not in TITLE_COLUMNS)


def _rows(*rows: dict[str, str]) -> tuple[dict[str, str], ...]:
    return tuple(rows)


CHILD_ROWS = {
    "character_spell": _rows(
        {"guid": "189", "spell": "100"},
        {"guid": "189", "spell": "200"},
        {"guid": "189", "spell": "300"},
        {"guid": "189", "spell": "400"},
        {"guid": "189", "spell": "500"},
    ),
    "character_aura": _rows(
        {"guid": "189", "spell": "100", "caster_guid": "0", "item_guid": "0"},
        {"guid": "189", "spell": "400", "caster_guid": "0", "item_guid": "0"},
    ),
    "character_action": _rows(
        {"guid": "189", "button": "1", "action": "100", "type": "0"},
        {"guid": "189", "button": "2", "action": "200", "type": "0"},
        {"guid": "189", "button": "3", "action": "400", "type": "0"},
        {"guid": "189", "button": "4", "action": "1001", "type": "128"},
        {"guid": "189", "button": "5", "action": "1003", "type": "128"},
    ),
    "character_spell_cooldown": _rows({"guid": "189", "SpellId": "100", "time": "123"}),
    "character_reputation": _rows(
        {"guid": "189", "faction": "40", "standing": "5"},
        {"guid": "189", "faction": "41", "standing": "5"},
    ),
    "character_skills": _rows({"guid": "189", "skill": "50", "value": "300", "max": "300"}),
    "character_queststatus": _rows(
        {"guid": "189", "quest": "3000", "status": "1"},
        {"guid": "189", "quest": "3001", "status": "1"},
        {"guid": "189", "quest": "3003", "status": "1"},
    ),
    "character_account_data": _rows({"guid": "189", "type": "1", "time": "0", "data": "abc"}),
    "character_declinedname": _rows({"guid": "189", "genitive": "Fixture"}),
    "character_inventory": _rows(
        {"guid": "189", "bag": "0", "slot": "19", "item": "9001", "item_template": "1000"},
        {"guid": "189", "bag": "9001", "slot": "0", "item": "9002", "item_template": "1001"},
        {"guid": "189", "bag": "0", "slot": "20", "item": "9003", "item_template": "1003"},
        {"guid": "189", "bag": "9005", "slot": "0", "item": "9004", "item_template": "1000"},
        {"guid": "189", "bag": "0", "slot": "21", "item": "9005", "item_template": "1003"},
        {"guid": "189", "bag": "0", "slot": "22", "item": "9006", "item_template": "1000"},
    ),
    "item_instance": _rows(
        {
            "guid": "9001",
            "itemEntry": "1000",
            "randomPropertyId": "20",
            "enchantments": enchantments_by_slot(slot0=10, slot6=40, slot8=30, slot9=31),
            "creatorGuid": "77",
            "giftCreatorGuid": "0",
            "itemTextId": "7000",
            "durability": "50",
        },
        {
            "guid": "9002",
            "itemEntry": "1001",
            "randomPropertyId": "21",
            "enchantments": enchantments_by_slot(),
            "creatorGuid": "0",
            "giftCreatorGuid": "0",
            "itemTextId": "0",
            "durability": "40",
        },
        {
            "guid": "9003",
            "itemEntry": "1003",
            "randomPropertyId": "0",
            "enchantments": enchantments_by_slot(),
            "creatorGuid": "0",
            "giftCreatorGuid": "0",
            "itemTextId": "0",
            "durability": "30",
        },
        {
            "guid": "9004",
            "itemEntry": "1000",
            "randomPropertyId": "0",
            "enchantments": enchantments_by_slot(),
            "creatorGuid": "0",
            "giftCreatorGuid": "0",
            "itemTextId": "0",
            "durability": "20",
        },
        {
            "guid": "9005",
            "itemEntry": "1003",
            "randomPropertyId": "0",
            "enchantments": enchantments_by_slot(),
            "creatorGuid": "0",
            "giftCreatorGuid": "0",
            "itemTextId": "0",
            "durability": "10",
        },
        {
            "guid": "9006",
            "itemEntry": "1000",
            "randomPropertyId": "0",
            "enchantments": enchantments_by_slot(slot0=11),
            "creatorGuid": "0",
            "giftCreatorGuid": "0",
            "itemTextId": "0",
            "durability": "5",
        },
    ),
    "item_loot": _rows({"guid": "9001", "owner_guid": "189", "itemid": "1000", "amount": "1"}),
    "item_text": _rows({"id": "7000", "text": "Hello"}),
    "character_gifts": _rows({"guid": "189", "item_guid": "9001", "entry": "1000"}),
    "character_pet": _rows(
        {"id": "5000", "entry": "60", "owner": "189", "name": "Rex", "abdata": pet_action_bar((1, 200), (1, 300))},
        {"id": "5001", "entry": "61", "owner": "189", "name": "Lost", "abdata": ""},
    ),
    "pet_spell": _rows(
        {"guid": "5000", "spell": "100"},
        {"guid": "5000", "spell": "200"},
        {"guid": "5001", "spell": "100"},
    ),
    "pet_aura": _rows({"guid": "5000", "spell": "100"}),
    "pet_spell_cooldown": _rows({"guid": "5000", "spell": "100"}),
    "character_pet_declinedname": _rows({"id": "5000", "owner": "189", "name": "Rex"}),
}

TARGET_TABLES = frozenset(table_name for table_name in PLANNED_TABLES if table_name != "character_declinedname")


def _references(record_ids: set[int], names_by_id: dict[int, str]) -> ContentCategory:
    return ContentCategory(record_ids=frozenset(record_ids), names_by_id=names_by_id)


SOURCE_INDEX = ContentCatalog(categories={
    "spell": _references({100, 200, 300, 400, 500}, {100: "Kept Spell", 200: "Renamed Spell", 300: "Lost Spell", 400: "Talent Spell", 500: "Evasion"}),
    "item": _references({1000, 1001, 1003}, {1000: "Kept Item", 1001: "Mapped Item", 1003: "Lost Item"}),
    "quest": _references({3000, 3001, 3003}, {3000: "Quest Kept", 3001: "Quest Mapped", 3003: "Quest Lost"}),
    "faction": _references({40, 41}, {40: "Kept Faction", 41: "Lost Faction"}),
    "skill": _references({50}, {50: "Swords"}),
    "creature": _references({60, 61}, {60: "Kept Pet", 61: "Lost Pet"}),
    "enchant": _references({10, 11, 30, 31, 40}, {10: "Kept Enchant", 11: "Lost Enchant", 30: "Kept Property One", 31: "Kept Property Two", 40: "Bonus Enchant"}),
    "random_property": _references({20, 21}, {20: "Kept Property", 21: "Lost Property"}),
})

TARGET_INDEX = ContentCatalog(categories={
    "spell": _references({100, 201, 400, 501, 502}, {100: "Kept Spell", 201: "Renamed Spell", 400: "Talent Spell", 501: "Evasion", 502: "Evasion"}),
    "item": _references({1000, 1002}, {1000: "Kept Item", 1002: "Mapped Item"}),
    "quest": _references({3000, 3002}, {3000: "Quest Kept", 3002: "Quest Mapped"}),
    "faction": _references({40}, {40: "Kept Faction"}),
    "skill": _references({50}, {50: "Swords"}),
    "creature": _references({60}, {60: "Kept Pet"}),
    "enchant": _references({10, 30, 31, 40}, {10: "Kept Enchant", 30: "Kept Property One", 31: "Kept Property Two", 40: "Bonus Enchant"}),
    "random_property": _references({20}, {20: "Kept Property"}),
})


def build_fixture_source() -> SourceCharacter:
    """Return the fixture character, with one row group per rule."""
    return SourceCharacter.from_tables(SUMMARY, dict(CHARACTER_ROW), dict(CHILD_ROWS), inferred_column_types_by_table())


def build_fixture_plan() -> CharacterPlan:
    """Return the plan the fixture character produces, without touching a database."""
    target = CharacterRowTarget(columns=TARGET_COLUMNS, account_id=25, start_location=START_LOCATION, expansion=Expansion.CLASSIC)
    classification = decide_character(
        build_fixture_source(),
        SOURCE_INDEX,
        TARGET_INDEX,
        target,
        TARGET_TABLES,
        TALENT_SPELLS,
    )
    return CharacterPlan(
        character=SUMMARY,
        source_expansion=Expansion.TBC,
        target_expansion=Expansion.CLASSIC,
        account=ACCOUNT,
        decisions=classification,
    )
