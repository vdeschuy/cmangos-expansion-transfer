from __future__ import annotations

from dataclasses import dataclass

from ..enchantments import decode_enchantments
from ...rows import TableRow


@dataclass(frozen=True)
class ItemInstanceRow(TableRow):
    table_name = "item_instance"
    column_names = {
        "item_entry": "itemEntry",
        "random_property_id": "randomPropertyId",
        "creator_guid": "creatorGuid",
        "gift_creator_guid": "giftCreatorGuid",
        "item_text_id": "itemTextId",
    }

    decoders = {"enchantments": decode_enchantments}

    guid: int | None = None
    item_entry: int | None = None
    random_property_id: int | None = None
    enchantments: tuple[int, ...] | None = None
    creator_guid: int | None = None
    gift_creator_guid: int | None = None
    item_text_id: int | None = None


@dataclass(frozen=True)
class ItemLootRow(TableRow):
    table_name = "item_loot"

    guid: int | None = None


@dataclass(frozen=True)
class ItemTextRow(TableRow):
    table_name = "item_text"

    id: int | None = None
    text: str | None = None


@dataclass(frozen=True)
class CharacterGiftsRow(TableRow):
    table_name = "character_gifts"
    column_names = {"item_guid": "item_guid"}

    guid: int | None = None
    item_guid: int | None = None
    entry: int | None = None
