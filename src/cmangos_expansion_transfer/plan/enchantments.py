from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ..expansion import Expansion

PERMANENT_SLOT = 0 # For example, Mongoose on a weapon, Enchant Bracer – Assault, Fiery Weapon, etc.
TEMPORARY_SLOT = 1 # For example, Instant Poison, a Sharpening Stone on a blade, a Wizard Oil on a weapon, etc.
SLOT_WIDTH = 3


@dataclass(frozen=True)
class EnchantmentLayout:
    """One expansion's enchantment slots: how many there are, and which hold the random property's enchantments."""

    slot_count: int
    random_property_slots: tuple[int, ...]


# Each core writes a random property's enchantments into its own slots.
LAYOUTS = {
    Expansion.CLASSIC: EnchantmentLayout(slot_count=7, random_property_slots=(3, 4, 5)),
    Expansion.TBC: EnchantmentLayout(slot_count=11, random_property_slots=(8, 9, 10)),
    Expansion.WOTLK: EnchantmentLayout(slot_count=12, random_property_slots=(8, 9, 10, 11)),
}

LAYOUT_BY_SLOT_COUNT = {layout.slot_count: layout for layout in LAYOUTS.values()}


def layout_for(expansion: Expansion) -> EnchantmentLayout:
    """Return the enchantment layout of one expansion."""
    return LAYOUTS[expansion]


def target_slot_for(source_slot: int, source_slot_count: int, target_layout: EnchantmentLayout) -> int | None:
    """Return the slot the target uses for one source slot, or None when it has no such slot."""
    if source_slot in (PERMANENT_SLOT, TEMPORARY_SLOT):
        return source_slot
    source_layout = LAYOUT_BY_SLOT_COUNT.get(source_slot_count)
    if source_layout is None or source_slot not in source_layout.random_property_slots:
        return None
    index = source_layout.random_property_slots.index(source_slot)
    if index >= len(target_layout.random_property_slots):
        return None
    return target_layout.random_property_slots[index]


def decode_enchantments(stored: str) -> tuple[int, ...]:
    """Turn a stored enchantment string into the flat integers the rules work with."""
    return tuple(int(token) for token in stored.split())


def encode_enchantments(enchantment_values: Sequence[int]) -> str:
    """Turn the integers back into the string the database column holds."""
    return " ".join(str(value) for value in enchantment_values)


def translate_enchantments(enchantment_values: Sequence[int], random_property_id: int, target_layout: EnchantmentLayout) -> tuple[int, ...]:
    """Rebuild the item's enchantment values in the target's layout, dropping slots it cannot hold."""
    source_triples = _slot_triples(enchantment_values)
    source_layout = LAYOUT_BY_SLOT_COUNT.get(len(source_triples))
    target_triples = _zero_triples(target_layout.slot_count)
    for slot in (PERMANENT_SLOT, TEMPORARY_SLOT):
        if slot < len(source_triples):
            target_triples[slot] = source_triples[slot]
    if random_property_id > 0 and source_layout is not None:
        for source_slot, target_slot in zip(source_layout.random_property_slots, target_layout.random_property_slots):
            if not _copy_slot(source_triples, target_triples, source_slot, target_slot):
                break
    return tuple(value for triple in target_triples for value in triple)


def _slot_triples(enchantment_values: Sequence[int]) -> list[list[int]]:
    """
    Split the flat enchantment values into one triple per slot.

    In MaNGOS's item_instance.enchantments format each slot stores three numbers:
    The enchantment's ID first, then the two bookkeeping values the core keeps for that slot (remaining duration and charges).
    This tool only ever looks at the first one; the other two ride along untouched with the triple.
    """
    triples: list[list[int]] = []
    for slot in range(len(enchantment_values) // SLOT_WIDTH):
        start = slot * SLOT_WIDTH
        triples.append(list(enchantment_values[start:start + SLOT_WIDTH]))
    return triples


def _zero_triples(slot_count: int) -> list[list[int]]:
    """Return one fresh all-zero triple per slot."""
    triples: list[list[int]] = []
    for _ in range(slot_count):
        triples.append([0] * SLOT_WIDTH)
    return triples


def _copy_slot(source_triples: list[list[int]], target_triples: list[list[int]], source_slot: int, target_slot: int) -> bool:
    """Copy one source slot into the target slot, returning False when either side lacks it."""
    if source_slot >= len(source_triples) or target_slot >= len(target_triples):
        return False
    target_triples[target_slot] = source_triples[source_slot]
    return True
