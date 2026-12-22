from __future__ import annotations

from ..character import SourceCharacter
from ..rows.character import ACTION_TYPE_MASK, ITEM_ACTION_TYPE


def used_world_ids_by_category(source: SourceCharacter) -> dict[str, frozenset[int]]:
    """Return the world record IDs the character can refer to, by category."""
    item_ids = {item.item_entry for item in source.items if item.item_entry is not None}
    if source.character is not None and source.character.ammo_id:
        item_ids.add(source.character.ammo_id)
    for row in source.actions:
        if (row.type & ACTION_TYPE_MASK) == ITEM_ACTION_TYPE:
            item_ids.add(row.action)
    quest_rows = (
        *source.quest_statuses,
        *source.quest_statuses_daily,
        *source.quest_statuses_weekly,
        *source.quest_statuses_monthly,
    )
    creature_ids = {pet.entry for pet in source.pets}
    return {
        "item": frozenset(item_ids),
        "quest": frozenset(row.quest for row in quest_rows),
        "creature": frozenset(creature_ids),
    }
