"""Tests for the enchantment slot translation."""

import unittest

from cmangos_expansion_transfer.plan.enchantments import EnchantmentLayout, PERMANENT_SLOT, SLOT_WIDTH, TEMPORARY_SLOT
from tests.plan.decisions.support import *  # noqa: F401,F403

RANDOM_PROPERTY_ID = 524
PERMANENT_ENCHANT = 101
TEMPORARY_ENCHANT = 102
RANDOM_PROPERTY_ENCHANTS = (201, 202, 203)
# Slot 6 is neither the permanent or temporary slot nor a random-property slot in the TBC layout.
UNMAPPED_SLOT = 6
UNMAPPED_ENCHANT = 92


def enchantment_values(layout: EnchantmentLayout, slot_enchantments: dict[int, int]) -> tuple[int, ...]:
    """Return a zeroed enchantment sequence with the named slots set."""
    values = [0] * (layout.slot_count * SLOT_WIDTH)
    for slot, enchantment in slot_enchantments.items():
        values[slot * SLOT_WIDTH] = enchantment
    return tuple(values)


def enchantment_at(values: tuple[int, ...], slot: int) -> int:
    """Return the enchantment ID stored in one slot of an enchantment sequence."""
    return values[slot * SLOT_WIDTH]


def nonzero_slots(values: tuple[int, ...], layout: EnchantmentLayout) -> dict[int, int]:
    """Return the enchantment ID of every non-zero slot in one layout."""
    return {slot: enchantment_at(values, slot) for slot in range(layout.slot_count) if enchantment_at(values, slot)}


class TranslateEnchantmentsTest(unittest.TestCase):
    def test_a_tbc_random_property_moves_to_the_classic_property_slots(self):
        source = enchantment_values(
            TBC_ENCHANTMENT_LAYOUT,
            dict(zip(TBC_ENCHANTMENT_LAYOUT.random_property_slots, RANDOM_PROPERTY_ENCHANTS)),
        )
        translated = translate_enchantments(source, RANDOM_PROPERTY_ID, CLASSIC_ENCHANTMENT_LAYOUT)
        self.assertEqual(len(translated), CLASSIC_ENCHANTMENT_LAYOUT.slot_count * SLOT_WIDTH)
        self.assertEqual(
            [enchantment_at(translated, slot) for slot in CLASSIC_ENCHANTMENT_LAYOUT.random_property_slots],
            list(RANDOM_PROPERTY_ENCHANTS),
        )

    def test_a_suffix_item_keeps_no_property_slots(self):
        source = enchantment_values(TBC_ENCHANTMENT_LAYOUT, {UNMAPPED_SLOT: UNMAPPED_ENCHANT})
        translated = translate_enchantments(source, 0, CLASSIC_ENCHANTMENT_LAYOUT)
        self.assertEqual(len(translated), CLASSIC_ENCHANTMENT_LAYOUT.slot_count * SLOT_WIDTH)
        self.assertEqual(set(translated), {0})

    def test_the_permanent_and_temporary_slots_are_kept(self):
        source = enchantment_values(
            TBC_ENCHANTMENT_LAYOUT,
            {PERMANENT_SLOT: PERMANENT_ENCHANT, TEMPORARY_SLOT: TEMPORARY_ENCHANT},
        )
        translated = translate_enchantments(source, 0, CLASSIC_ENCHANTMENT_LAYOUT)
        self.assertEqual(
            (enchantment_at(translated, PERMANENT_SLOT), enchantment_at(translated, TEMPORARY_SLOT)),
            (PERMANENT_ENCHANT, TEMPORARY_ENCHANT),
        )

    def test_a_classic_random_property_moves_to_the_tbc_property_slots(self):
        source = enchantment_values(
            CLASSIC_ENCHANTMENT_LAYOUT,
            {
                PERMANENT_SLOT: PERMANENT_ENCHANT,
                TEMPORARY_SLOT: TEMPORARY_ENCHANT,
                **dict(zip(CLASSIC_ENCHANTMENT_LAYOUT.random_property_slots, RANDOM_PROPERTY_ENCHANTS)),
            },
        )
        translated = translate_enchantments(source, RANDOM_PROPERTY_ID, TBC_ENCHANTMENT_LAYOUT)
        self.assertEqual(len(translated), TBC_ENCHANTMENT_LAYOUT.slot_count * SLOT_WIDTH)
        self.assertEqual(
            nonzero_slots(translated, TBC_ENCHANTMENT_LAYOUT),
            {
                PERMANENT_SLOT: PERMANENT_ENCHANT,
                TEMPORARY_SLOT: TEMPORARY_ENCHANT,
                **dict(zip(TBC_ENCHANTMENT_LAYOUT.random_property_slots, RANDOM_PROPERTY_ENCHANTS)),
            },
        )
