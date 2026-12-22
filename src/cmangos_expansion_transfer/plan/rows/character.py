from __future__ import annotations

from dataclasses import dataclass

from ...rows import TableRow

# The two leftmost bits of character_action.type say what the button points at; the rightmost bit marks a click variant.
# The mask keeps the two leftmost bits, so both variants of one kind compare equal.
ACTION_TYPE_MASK = 0xC0
SPELL_ACTION_TYPE = 0x00
MACRO_ACTION_TYPE = 0x40
ITEM_ACTION_TYPE = 0x80
ACTION_CATEGORY_BY_TYPE = {SPELL_ACTION_TYPE: "spell", ITEM_ACTION_TYPE: "item"}


@dataclass(frozen=True)
class CharactersRow(TableRow):
    table_name = "characters"
    column_names = {"class_id": "class", "ammo_id": "ammoId"}

    guid: int | None = None
    name: str | None = None
    account: int | None = None
    level: int | None = None
    race: int | None = None
    class_id: int | None = None
    online: int | None = None
    ammo_id: int | None = None


@dataclass(frozen=True)
class CharacterHomebindRow(TableRow):
    table_name = "character_homebind"

    guid: int | None = None
    map: int | None = None
    zone: int | None = None
    position_x: str | None = None
    position_y: str | None = None
    position_z: str | None = None


@dataclass(frozen=True)
class CharacterSpellRow(TableRow):
    table_name = "character_spell"

    guid: int | None = None
    spell: int | None = None


@dataclass(frozen=True)
class CharacterAuraRow(TableRow):
    table_name = "character_aura"

    guid: int | None = None
    spell: int | None = None


@dataclass(frozen=True)
class CharacterActionRow(TableRow):
    table_name = "character_action"

    guid: int | None = None
    button: int | None = None
    action: int | None = None
    type: int | None = None


@dataclass(frozen=True)
class CharacterReputationRow(TableRow):
    table_name = "character_reputation"

    guid: int | None = None
    faction: int | None = None


@dataclass(frozen=True)
class CharacterSkillsRow(TableRow):
    table_name = "character_skills"

    guid: int | None = None
    skill: int | None = None


@dataclass(frozen=True)
class CharacterQueststatusRow(TableRow):
    table_name = "character_queststatus"

    guid: int | None = None
    quest: int | None = None


@dataclass(frozen=True)
class CharacterQueststatusDailyRow(TableRow):
    table_name = "character_queststatus_daily"

    guid: int | None = None
    quest: int | None = None


@dataclass(frozen=True)
class CharacterQueststatusWeeklyRow(TableRow):
    table_name = "character_queststatus_weekly"

    guid: int | None = None
    quest: int | None = None


@dataclass(frozen=True)
class CharacterQueststatusMonthlyRow(TableRow):
    table_name = "character_queststatus_monthly"

    guid: int | None = None
    quest: int | None = None


@dataclass(frozen=True)
class CharacterSpellCooldownRow(TableRow):
    table_name = "character_spell_cooldown"
    column_names = {"spell_id": "SpellId"}

    guid: int | None = None
    spell_id: int | None = None


@dataclass(frozen=True)
class CharacterAccountDataRow(TableRow):
    table_name = "character_account_data"

    guid: int | None = None


@dataclass(frozen=True)
class CharacterDeclinednameRow(TableRow):
    table_name = "character_declinedname"

    guid: int | None = None


@dataclass(frozen=True)
class CharacterInventoryRow(TableRow):
    table_name = "character_inventory"

    guid: int | None = None
    bag: int | None = None
    slot: int | None = None
    item: int | None = None
    item_template: int | None = None
