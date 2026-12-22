from __future__ import annotations

from dataclasses import dataclass

from ..character import SourceCharacter
from ..rows import CharacterInventoryRow, ItemInstanceRow
from ...rows import Value
from .model import FieldChange, PlanDecisions, RowDecision, merge_decisions
from ..enchantments import SLOT_WIDTH, EnchantmentLayout, encode_enchantments, layout_for, target_slot_for, translate_enchantments
from ..content import ContentCatalog
from .resolve import ReferenceDecision, record_name, resolve_reference
from .model import Outcome
from .model import RowToWrite
from ...expansion import Expansion

ITEM_INSTANCE_TABLE = "item_instance"
ITEM_DEPENDANT_TABLES = ("character_gifts", "character_inventory", "item_loot", "item_text")
ITEM_TABLES = ("character_gifts", "character_inventory", ITEM_INSTANCE_TABLE, "item_loot", "item_text")


@dataclass(frozen=True)
class DroppedItems:
    """Every dropped item GUID, and the dropped bag that took each one with it."""

    all_dropped_guids: frozenset[int]
    dropped_with_bag: dict[int, int]


def decide_items(
    source: SourceCharacter,
    source_catalog: ContentCatalog,
    target_catalog: ContentCatalog,
    target_expansion: Expansion,
) -> PlanDecisions:
    """Decide the inventory items, dropping the contents of a dropped bag."""
    target_enchantment_layout = layout_for(target_expansion)
    item_rows = _referenced_items(source)
    resolutions_by_item_guid = _resolution_by_item_guid(item_rows, source_catalog, target_catalog)
    contents_by_bag = _contents_by_bag(source.inventory)
    dropped_items = _dropped_items(resolutions_by_item_guid, contents_by_bag)
    kept_item_guids = _kept_item_guids(resolutions_by_item_guid, dropped_items)
    target_values_by_item_guid, resets_by_item_guid = _item_adjustments_by_guid(
        item_rows, resolutions_by_item_guid, source_catalog, target_catalog, target_enchantment_layout
    )
    item_decisions = [
        _decide_item(item, resolutions_by_item_guid, dropped_items, target_values_by_item_guid, resets_by_item_guid, source_catalog) for item in item_rows
    ]
    item_decisions.append(_decide_item_dependants(source, kept_item_guids, target_values_by_item_guid))
    merged = merge_decisions(item_decisions)
    return PlanDecisions(decisions=merged.decisions, tables=ITEM_TABLES)


def _referenced_items(source: SourceCharacter) -> tuple[ItemInstanceRow, ...]:
    """Keep only the items held by a table the copy transfers."""
    referenced_guids = _referenced_item_guids(source)
    return tuple(item for item in source.items if item.guid in referenced_guids)


def _referenced_item_guids(source: SourceCharacter) -> frozenset[int]:
    item_guids: set[int] = set()
    for slot in source.inventory:
        if slot.item is not None:
            item_guids.add(slot.item)
        if slot.bag:
            item_guids.add(slot.bag)
    item_guids.update(gift.item_guid for gift in source.gifts if gift.item_guid is not None)
    item_guids.update(loot.guid for loot in source.item_loot if loot.guid is not None)
    return frozenset(item_guids)


def _resolution_by_item_guid(
    item_rows: tuple[ItemInstanceRow, ...],
    source_catalog: ContentCatalog,
    target_catalog: ContentCatalog,
) -> dict[int, ReferenceDecision]:
    return {
        item.guid: resolve_reference("item", item.item_entry, source_catalog, target_catalog) for item in item_rows
    }


def _contents_by_bag(inventory_rows: tuple[CharacterInventoryRow, ...]) -> dict[int, list[int]]:
    contents_by_bag: dict[int, list[int]] = {}
    for slot in inventory_rows:
        bag_guid = slot.bag
        if bag_guid != 0:
            contents_by_bag.setdefault(bag_guid, []).append(slot.item)
    return contents_by_bag


def _dropped_items(resolutions: dict[int, ReferenceDecision], contents_by_bag: dict[int, list[int]]) -> DroppedItems:
    dropped_on_their_own = _dropped_on_their_own(resolutions)
    dropped_with_bag = _drops_inside_bags(dropped_on_their_own, contents_by_bag)
    all_dropped_guids = frozenset(dropped_on_their_own | set(dropped_with_bag))
    return DroppedItems(all_dropped_guids=all_dropped_guids, dropped_with_bag=dropped_with_bag)


def _dropped_on_their_own(resolutions: dict[int, ReferenceDecision]) -> set[int]:
    return {item_guid for item_guid, resolution in resolutions.items() if resolution.outcome is Outcome.DROPPED}


def _drops_inside_bags(own_dropped_guids: set[int], contents_by_bag: dict[int, list[int]]) -> dict[int, int]:
    dropped_with_bag: dict[int, int] = {}
    for bag_guid in own_dropped_guids:
        for item_guid in contents_by_bag.get(bag_guid, ()):
            if item_guid not in own_dropped_guids:
                dropped_with_bag[item_guid] = bag_guid
    return dropped_with_bag


def _kept_item_guids(
    resolutions_by_item_guid: dict[int, ReferenceDecision],
    dropped_items: DroppedItems,
) -> frozenset[int]:
    """Return the GUIDs of items that survive, so their dependant rows survive with them."""
    return frozenset(item_guid for item_guid in resolutions_by_item_guid if item_guid not in dropped_items.all_dropped_guids)


def _item_adjustments_by_guid(
    item_rows: tuple[ItemInstanceRow, ...],
    resolutions_by_item_guid: dict[int, ReferenceDecision],
    source_catalog: ContentCatalog,
    target_catalog: ContentCatalog,
    target_enchantment_layout: EnchantmentLayout,
) -> tuple[dict[int, dict[str, Value]], dict[int, tuple[FieldChange, ...]]]:
    """Return each item's target values and the field resets that produced them, keyed by item GUID."""
    target_values_by_item_guid: dict[int, dict[str, Value]] = {}
    resets_by_item_guid: dict[int, tuple[FieldChange, ...]] = {}
    for item in item_rows:
        target_values, resets = _item_adjustments(item, resolutions_by_item_guid[item.guid], source_catalog, target_catalog, target_enchantment_layout)
        target_values_by_item_guid[item.guid] = target_values
        resets_by_item_guid[item.guid] = resets
    return target_values_by_item_guid, resets_by_item_guid


def _item_adjustments(
    item: ItemInstanceRow,
    resolution: ReferenceDecision,
    source_catalog: ContentCatalog,
    target_catalog: ContentCatalog,
    target_enchantment_layout: EnchantmentLayout,
) -> tuple[dict[str, Value], tuple[FieldChange, ...]]:
    """Return the item row's target values and the field resets that produced them."""
    target_values: dict[str, Value] = dict(item)
    target_entry = resolution.target_id if resolution.outcome is Outcome.MAPPED else item.item_entry
    target_values["itemEntry"] = target_entry
    source_enchantments = item.enchantments or ()
    enchantment_values = list(source_enchantments)
    cleared_enchant_slots = _cleared_enchant_slots(enchantment_values, source_catalog, target_catalog) if "enchantments" in target_values else []
    _clear_random_property(target_values, item.random_property_id or 0, source_catalog, target_catalog)
    if "enchantments" in target_values:
        surviving_property_id = int(target_values.get("randomPropertyId") or 0)
        target_values["enchantments"] = encode_enchantments(translate_enchantments(enchantment_values, surviving_property_id, target_enchantment_layout))
    for column_name in ("creatorGuid", "giftCreatorGuid"):
        if column_name in target_values:
            target_values[column_name] = "0"
    return target_values, _item_resets(item, target_values, source_enchantments, cleared_enchant_slots, source_catalog, target_enchantment_layout)


def _cleared_enchant_slots(enchantment_values: list[int], source_catalog: ContentCatalog, target_catalog: ContentCatalog) -> list[int]:
    """Zero every enchant ID the target does not keep in *enchantment_values*, and return the cleared slots."""
    cleared_slots: list[int] = []
    for slot in range(len(enchantment_values) // SLOT_WIDTH):
        enchant_id_index = slot * SLOT_WIDTH
        enchant_id = enchantment_values[enchant_id_index]
        if enchant_id == 0:
            continue
        enchant_resolution = resolve_reference("enchant", enchant_id, source_catalog, target_catalog)
        if enchant_resolution.outcome is not Outcome.KEPT:
            enchantment_values[enchant_id_index] = 0
            cleared_slots.append(slot)
    return cleared_slots


def _clear_random_property(target_values: dict[str, Value], random_property_id: int, source_catalog: ContentCatalog, target_catalog: ContentCatalog) -> None:
    """Clear the random property in *target_values* when it does not survive.

    The source row's randomPropertyId is 0 for an item with no random property, negative for a
    random suffix, and a positive ItemRandomProperties.dbc ID otherwise. A suffix is never
    carried so it is set to having no random property; a positive ID survives only when the target resolves it as KEPT.
    """
    if random_property_id < 0:
        target_values["randomPropertyId"] = "0"
        return
    if random_property_id > 0:
        resolution = resolve_reference("random_property", random_property_id, source_catalog, target_catalog)
        if resolution.outcome is not Outcome.KEPT:
            target_values["randomPropertyId"] = "0"


def _item_resets(
    item: ItemInstanceRow,
    target_values: dict[str, Value],
    source_enchantments: tuple[int, ...],
    cleared_enchant_slots: list[int],
    source_catalog: ContentCatalog,
    target_enchantment_layout: EnchantmentLayout,
) -> tuple[FieldChange, ...]:
    """Return one reset per field the item rule clears, with the note the report prints."""
    item_entry = item.item_entry
    item_identity = {
        "source_id": item_entry,
        "source_name": record_name(source_catalog, "item", item_entry),
    }
    resets = _enchant_resets(item_identity, target_values, source_enchantments, cleared_enchant_slots, target_enchantment_layout)
    random_property_reset = _random_property_reset(item_identity, item, target_values)
    if random_property_reset is not None:
        resets.append(random_property_reset)
    resets.extend(_cleared_guid_resets(item, item_identity))
    return tuple(resets)


def _enchant_resets(
    item_identity: dict[str, object],
    target_values: dict[str, Value],
    source_enchantments: tuple[int, ...],
    cleared_enchant_slots: list[int],
    target_enchantment_layout: EnchantmentLayout,
) -> list[FieldChange]:
    """Return one reset for every enchant slot the target does not keep."""
    source_slot_count = len(source_enchantments) // 3
    resets: list[FieldChange] = []
    for source_slot in cleared_enchant_slots:
        target_slot = target_slot_for(source_slot, source_slot_count, target_enchantment_layout)
        note = f"enchant slot {target_slot} cleared" if target_slot is not None else f"enchant slot {source_slot} not carried (the target layout has no such slot)"
        resets.append(FieldChange(
            column_names=("enchantments",),
            note=note,
            old_values={"enchantments": encode_enchantments(source_enchantments)},
            new_values={"enchantments": target_values.get("enchantments")},
            **item_identity,
        ))
    return resets


def _random_property_reset(item_identity: dict[str, object], item: ItemInstanceRow, target_values: dict[str, Value]) -> FieldChange | None:
    """Return the reset for a cleared random property, or None when the property survives."""
    random_property_id = item.random_property_id or 0
    if random_property_id == 0 or target_values.get("randomPropertyId") != "0":
        return None
    note = "random suffix cleared" if random_property_id < 0 else "random property cleared"
    return FieldChange(
        column_names=("randomPropertyId",),
        note=note,
        old_values={"randomPropertyId": item.get("randomPropertyId", "0")},
        new_values={"randomPropertyId": "0"},
        **item_identity,
    )


def _cleared_guid_resets(item: ItemInstanceRow, item_identity: dict[str, object]) -> list[FieldChange]:
    """Return one reset for each creator GUID the item still carries."""
    resets: list[FieldChange] = []
    for column_name, field_name in (("creatorGuid", "creator_guid"), ("giftCreatorGuid", "gift_creator_guid")):
        if getattr(item, field_name) or 0:
            resets.append(FieldChange(
                column_names=(column_name,),
                note=f"{column_name} cleared",
                old_values={column_name: item[column_name]},
                new_values={column_name: "0"},
                **item_identity,
            ))
    return resets


def _decide_item(
    item: ItemInstanceRow,
    resolutions_by_item_guid: dict[int, ReferenceDecision],
    dropped_items: DroppedItems,
    target_values_by_item_guid: dict[int, dict[str, Value]],
    resets_by_item_guid: dict[int, tuple[FieldChange, ...]],
    source_catalog: ContentCatalog,
) -> PlanDecisions:
    """Decide one item, including the contents it takes with it and its resets."""
    item_guid = item.guid
    bag_guid = dropped_items.dropped_with_bag.get(item_guid)
    if bag_guid is not None:
        return _item_decisions(_item_decision(item, source_catalog, Outcome.DROPPED, note=f"inside dropped bag {bag_guid}"))
    if item_guid in dropped_items.all_dropped_guids:
        return _item_decisions(_item_decision(item, source_catalog, Outcome.DROPPED))
    resolution = resolutions_by_item_guid[item_guid]
    return _item_decisions(_item_decision(
        item,
        source_catalog,
        resolution.outcome,
        target_id=resolution.target_id,
        target_values=target_values_by_item_guid[item_guid],
        field_changes=resets_by_item_guid[item_guid],
    ))


def _item_decision(
    item: ItemInstanceRow,
    source_catalog: ContentCatalog,
    outcome: Outcome,
    target_id: int | None = None,
    target_values: dict[str, Value] | None = None,
    field_changes: tuple[FieldChange, ...] = (),
    note: str = "",
) -> RowDecision:
    entry_id = item.item_entry
    return RowDecision(
        table_name=ITEM_INSTANCE_TABLE,
        outcome=outcome,
        source_id=entry_id,
        source_name=record_name(source_catalog, "item", entry_id),
        target_id=target_id,
        target_values=target_values,
        field_changes=field_changes,
        note=note,
        category="item",
    )


def _item_decisions(*decisions: RowDecision) -> PlanDecisions:
    return PlanDecisions(decisions=decisions, tables=(ITEM_INSTANCE_TABLE,))


def _decide_item_dependants(
    source: SourceCharacter,
    kept_item_guids: frozenset[int],
    target_values_by_item_guid: dict[int, dict[str, Value]],
) -> PlanDecisions:
    """Carry the rows that follow their item; a dropped item takes them with it."""
    rows = (
        *_gift_rows(source, kept_item_guids, target_values_by_item_guid),
        *_inventory_rows(source, kept_item_guids, target_values_by_item_guid),
        *_loot_rows(source, kept_item_guids),
        *_text_rows(source, kept_item_guids),
    )
    return PlanDecisions(
        decisions=tuple(
            RowDecision(table_name=row.table_name, outcome=Outcome.KEPT, target_values=row.columns)
            for row in rows
        ),
        tables=ITEM_DEPENDANT_TABLES,
    )


def _gift_rows(
    source: SourceCharacter,
    kept_item_guids: frozenset[int],
    target_values_by_item_guid: dict[int, dict[str, Value]],
):
    rows: list[RowToWrite] = []
    for gift in source.gifts:
        item_guid = gift.item_guid
        if item_guid in kept_item_guids:
            rows.append(RowToWrite("character_gifts", {**gift, "entry": target_values_by_item_guid[item_guid]["itemEntry"]}))
    return rows


def _inventory_rows(
    source: SourceCharacter,
    kept_item_guids: frozenset[int],
    target_values_by_item_guid: dict[int, dict[str, Value]],
):
    rows: list[RowToWrite] = []
    for slot in source.inventory:
        item_guid = slot.item
        if item_guid in kept_item_guids:
            item_template = target_values_by_item_guid[item_guid]["itemEntry"]
            rows.append(RowToWrite("character_inventory", {**slot, "item_template": item_template}))
    return rows


def _loot_rows(source: SourceCharacter, kept_item_guids: frozenset[int]):
    return [
        RowToWrite("item_loot", dict(loot))
        for loot in source.item_loot
        if loot.guid in kept_item_guids
    ]


def _text_rows(source: SourceCharacter, kept_item_guids: frozenset[int]):
    kept_text_ids = {
        item.item_text_id
        for item in source.items
        if (item.item_text_id or 0) != 0 and item.guid in kept_item_guids
    }
    return [
        RowToWrite("item_text", dict(text))
        for text in source.item_text
        if text.id in kept_text_ids
    ]
