"""Tests for items."""

import unittest

from cmangos_expansion_transfer.plan.enchantments import PERMANENT_SLOT, SLOT_WIDTH
from tests.plan.decisions.support import *  # noqa: F401,F403

class ItemsTest(unittest.TestCase):
    def test_items_inside_a_dropped_bag_are_dropped_with_it(self):
        source = make_source({
            "item_instance": (
                {"guid": "1", "itemEntry": "6948"},
                {"guid": "2", "itemEntry": "100"},
                {"guid": "3", "itemEntry": "999"},
                {"guid": "4", "itemEntry": "500"},
                {"guid": "5", "itemEntry": "6948"},
                {"guid": "6", "itemEntry": "100"},
            ),
            "character_inventory": (
                {"bag": "0", "item": "1"},
                {"bag": "0", "item": "2"},
                {"bag": "0", "item": "3"},
                {"bag": "0", "item": "4"},
                {"bag": "4", "item": "5"},
                {"bag": "4", "item": "6"},
            ),
        })
        decisions = decide_items(source, ITEM_SOURCE_INDEX, ITEM_TARGET_INDEX, Expansion.CLASSIC)
        self.assertEqual(decisions.kept_by_table["item_instance"], 1)
        self.assertEqual(decisions.kept_by_table["character_inventory"], 2)
        self.assertEqual(
            [(d.outcome, d.source_id, d.source_name, d.target_id, d.note) for d in decisions.decisions if d.outcome is not Outcome.KEPT],
            [
                (Outcome.MAPPED, 100, "Old Cloth", 101, ""),
                (Outcome.DROPPED, 999, "Gone", None, ""),
                (Outcome.DROPPED, 500, "TBC Bag", None, ""),
                (Outcome.DROPPED, 6948, "Hearthstone", None, "inside dropped bag 4"),
                (Outcome.DROPPED, 100, "Old Cloth", None, "inside dropped bag 4"),
            ],
        )
        self.assertEqual(
            decisions.written_rows,
            (
                RowToWrite("item_instance", {"guid": "1", "itemEntry": 6948}),
                RowToWrite("item_instance", {"guid": "2", "itemEntry": 101}),
                RowToWrite("character_inventory", {"bag": "0", "item": "1", "item_template": 6948}),
                RowToWrite("character_inventory", {"bag": "0", "item": "2", "item_template": 101}),
            ),
        )

    def test_a_mapped_item_reports_its_target_id(self):
        source = make_source({
            "item_instance": ({"guid": "2", "itemEntry": "100"},),
            "character_inventory": ({"bag": "0", "item": "2"},),
        })
        decisions = decide_items(source, ITEM_SOURCE_INDEX, ITEM_TARGET_INDEX, Expansion.CLASSIC)
        self.assertEqual(decisions.kept_by_table["item_instance"], 0)
        self.assertEqual(
            [(d.outcome, d.source_id, d.target_id) for d in decisions.decisions if d.table_name == "item_instance"],
            [(Outcome.MAPPED, 100, 101)],
        )
        self.assertEqual(
            decisions.written_rows,
            (
                RowToWrite("item_instance", {"guid": "2", "itemEntry": 101}),
                RowToWrite("character_inventory", {"bag": "0", "item": "2", "item_template": 101}),
            ),
        )

    def test_an_unreferenced_item_is_not_copied(self):
        source = make_source({
            "item_instance": (
                {"guid": "1", "itemEntry": "6948"},
                {"guid": "2", "itemEntry": "6948"},
            ),
            "character_inventory": ({"bag": "0", "item": "1"},),
        })
        decisions = decide_items(source, ITEM_SOURCE_INDEX, ITEM_TARGET_INDEX, Expansion.CLASSIC)
        self.assertEqual(decisions.kept_by_table["item_instance"], 1)
        self.assertEqual(
            decisions.written_rows,
            (
                RowToWrite("item_instance", {"guid": "1", "itemEntry": 6948}),
                RowToWrite("character_inventory", {"bag": "0", "item": "1", "item_template": 6948}),
            ),
        )

    def test_an_item_referenced_only_as_a_bag_is_kept(self):
        source = make_source({
            "item_instance": (
                {"guid": "1", "itemEntry": "6948"},
                {"guid": "2", "itemEntry": "6948"},
            ),
            "character_inventory": ({"bag": "1", "item": "2"},),
        })
        decisions = decide_items(source, ITEM_SOURCE_INDEX, ITEM_TARGET_INDEX, Expansion.CLASSIC)
        self.assertEqual(
            {row.columns["guid"] for row in decisions.written_rows if row.table_name == "item_instance"},
            {"1", "2"},
        )

    def test_item_dependants_follow_their_item(self):
        source = make_source({
            "item_instance": ({"guid": "7", "itemEntry": "100", "itemTextId": "30"},),
            "character_gifts": ({"guid": "189", "item_guid": "7", "entry": 100, "flags": "1"},),
            "item_loot": ({"guid": "7", "owner_guid": "189", "itemid": "500", "amount": "5", "property": "1178"},),
            "item_text": ({"id": "30", "text": "A gift"},),
        })
        decisions = decide_items(source, ITEM_SOURCE_INDEX, ITEM_TARGET_INDEX, Expansion.CLASSIC)
        self.assertEqual(
            decisions.written_rows,
            (
                RowToWrite("item_instance", {"guid": "7", "itemEntry": 101, "itemTextId": "30"}),
                RowToWrite("character_gifts", {"guid": "189", "item_guid": "7", "entry": 101, "flags": "1"}),
                RowToWrite("item_loot", {"guid": "7", "owner_guid": "189", "itemid": "500", "amount": "5", "property": "1178"}),
                RowToWrite("item_text", {"id": "30", "text": "A gift"}),
            ),
        )


class ItemResetsTest(unittest.TestCase):
    def test_enchant_slots_random_property_and_creators_are_reset(self):
        source = make_source({
            "item_instance": ({
                "guid": "1",
                "itemEntry": "6948",
                "enchantments": "0 0 0 200 0 0 300 0 0",
                "randomPropertyId": "1178",
                "creatorGuid": "42",
                "giftCreatorGuid": "0",
            },),
            "character_inventory": ({"bag": "0", "item": "1"},),
        })
        decisions = decide_items(source, RESET_SOURCE_INDEX, RESET_TARGET_INDEX, Expansion.CLASSIC)
        self.assertEqual(decisions.kept_by_table["item_instance"], 1)
        self.assertEqual([reset.note for reset in decisions.field_changes], ["enchant slot 2 not carried (the target layout has no such slot)", "random property cleared", "creatorGuid cleared"])
        self.assertEqual(
            decisions.written_rows,
            (
                RowToWrite("item_instance", {
                    "guid": "1",
                    "itemEntry": 6948,
                    "enchantments": "0 0 0 200 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0",
                    "randomPropertyId": "0",
                    "creatorGuid": "0",
                    "giftCreatorGuid": "0",
                }),
                RowToWrite("character_inventory", {"bag": "0", "item": "1", "item_template": 6948}),
            ),
        )

    def test_a_cleared_property_enchant_is_named_by_its_target_slot(self):
        tokens = ["0"] * (11 * 3)
        tokens[8 * 3] = "300"
        source = make_source({
            "item_instance": ({"guid": "1", "itemEntry": "6948", "enchantments": " ".join(tokens)},),
            "character_inventory": ({"bag": "0", "item": "1"},),
        })
        decisions = decide_items(source, RESET_SOURCE_INDEX, RESET_TARGET_INDEX, Expansion.CLASSIC)
        self.assertEqual([change.note for change in decisions.field_changes], ["enchant slot 3 cleared"])

    def test_a_classic_item_is_translated_to_the_tbc_layout(self):
        enchantments = ["0"] * (CLASSIC_ENCHANTMENT_LAYOUT.slot_count * SLOT_WIDTH)
        kept_property_slot = CLASSIC_ENCHANTMENT_LAYOUT.random_property_slots[1]
        cleared_property_slot = CLASSIC_ENCHANTMENT_LAYOUT.random_property_slots[0]
        enchantments[PERMANENT_SLOT * SLOT_WIDTH] = "200"
        enchantments[kept_property_slot * SLOT_WIDTH] = "200"
        enchantments[cleared_property_slot * SLOT_WIDTH] = "300"
        source = make_source({
            "item_instance": ({
                "guid": "1",
                "itemEntry": "6948",
                "enchantments": " ".join(enchantments),
                "randomPropertyId": "1179",
            },),
            "character_inventory": ({"bag": "0", "item": "1"},),
        })
        decisions = decide_items(source, RESET_SOURCE_INDEX, RESET_TARGET_INDEX, Expansion.TBC)
        target_enchantments = [int(token) for token in decisions.written_rows[0].columns["enchantments"].split()]
        self.assertEqual(len(target_enchantments), TBC_ENCHANTMENT_LAYOUT.slot_count * SLOT_WIDTH)
        target_kept_slot = TBC_ENCHANTMENT_LAYOUT.random_property_slots[1]
        nonzero_slots = {
            slot: target_enchantments[slot * SLOT_WIDTH]
            for slot in range(TBC_ENCHANTMENT_LAYOUT.slot_count)
            if target_enchantments[slot * SLOT_WIDTH]
        }
        self.assertEqual(nonzero_slots, {PERMANENT_SLOT: 200, target_kept_slot: 200})
        cleared_target_slot = TBC_ENCHANTMENT_LAYOUT.random_property_slots[0]
        self.assertEqual([change.note for change in decisions.field_changes], [f"enchant slot {cleared_target_slot} cleared"])

    def test_a_cleared_random_property_does_not_carry_its_property_enchantments(self):
        enchantments = ["0"] * (CLASSIC_ENCHANTMENT_LAYOUT.slot_count * SLOT_WIDTH)
        for slot in CLASSIC_ENCHANTMENT_LAYOUT.random_property_slots:
            enchantments[slot * SLOT_WIDTH] = "200"
        source = make_source({
            "item_instance": ({
                "guid": "1",
                "itemEntry": "6948",
                "enchantments": " ".join(enchantments),
                "randomPropertyId": "1178",
            },),
            "character_inventory": ({"bag": "0", "item": "1"},),
        })
        decisions = decide_items(source, RESET_SOURCE_INDEX, RESET_TARGET_INDEX, Expansion.TBC)
        target_enchantments = decisions.written_rows[0].columns["enchantments"].split()
        self.assertEqual(len(target_enchantments), TBC_ENCHANTMENT_LAYOUT.slot_count * SLOT_WIDTH)
        self.assertEqual(set(target_enchantments), {"0"})
        self.assertEqual([change.note for change in decisions.field_changes], ["random property cleared"])

    def test_a_negative_random_property_is_cleared_as_a_suffix(self):
        source = make_source({
            "item_instance": ({"guid": "1", "itemEntry": "6948", "randomPropertyId": "-1179"},),
            "character_inventory": ({"bag": "0", "item": "1"},),
        })
        decisions = decide_items(source, RESET_SOURCE_INDEX, RESET_TARGET_INDEX, Expansion.CLASSIC)
        self.assertEqual([reset.note for reset in decisions.field_changes], ["random suffix cleared"])

    def test_a_kept_enchant_and_property_produce_no_entries(self):
        source = make_source({
            "item_instance": ({"guid": "1", "itemEntry": "6948", "enchantments": "0 0 0 200 0 0", "randomPropertyId": "1179"},),
            "character_inventory": ({"bag": "0", "item": "1"},),
        })
        decisions = decide_items(source, RESET_SOURCE_INDEX, RESET_TARGET_INDEX, Expansion.CLASSIC)
        self.assertEqual(decisions.field_changes, ())


class ItemDependantsTest(unittest.TestCase):
    def test_inventory_gifts_loot_and_text_follow_their_item(self):
        source = make_source({
            "item_instance": (
                {"guid": "1", "itemEntry": "6948", "itemTextId": "77"},
                {"guid": "2", "itemEntry": "999"},
            ),
            "character_inventory": ({"bag": "0", "item": "1"}, {"bag": "0", "item": "2"}),
            "character_gifts": ({"item_guid": "1"}, {"item_guid": "2"}),
            "item_loot": ({"guid": "1"}, {"guid": "2"}),
            "item_text": ({"id": "77"}, {"id": "88"}),
        })
        decisions = decide_items(source, ITEM_SOURCE_INDEX, ITEM_TARGET_INDEX, Expansion.CLASSIC)
        self.assertEqual(decisions.kept_by_table["character_inventory"], 1)
        self.assertEqual(decisions.kept_by_table["character_gifts"], 1)
        self.assertEqual(decisions.kept_by_table["item_loot"], 1)
        self.assertEqual(decisions.kept_by_table["item_text"], 1)
        self.assertEqual([decision.source_id for decision in decisions.decisions if decision.outcome is not Outcome.KEPT], [999])

    def test_no_items_mean_no_dependant_rows(self):
        decisions = decide_items(make_source({}), ITEM_SOURCE_INDEX, ITEM_TARGET_INDEX, Expansion.CLASSIC)
        self.assertEqual(
            decisions.kept_by_table,
            {"character_gifts": 0, "character_inventory": 0, "item_instance": 0, "item_loot": 0, "item_text": 0},
        )
