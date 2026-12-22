"""Tests for compose."""

import unittest
from dataclasses import replace

from tests.plan.decisions.support import *  # noqa: F401,F403

class ComposeTest(unittest.TestCase):
    def test_every_row_type_and_the_character_row_are_combined(self):
        source = make_source({
            "character_spell": ({"spell": "10"},),
            "character_action": ({"button": "1", "action": "10", "type": "0"},),
        })
        decisions = decide_character(source, SOURCE_INDEX, TARGET_INDEX, CHARACTER_ROW_TARGET, TARGET_TABLES)
        self.assertEqual(decisions.kept_by_table["character_spell"], 1)
        self.assertEqual(decisions.kept_by_table["character_action"], 1)
        self.assertEqual(decisions.kept_by_table["characters"], 1)
        self.assertEqual(decisions.kept_by_table["character_homebind"], 1)
        self.assertEqual(len(decisions.field_changes), len(CHARACTER_ROW_RESET_NOTES) + 2)

    def test_a_table_the_target_lacks_is_dropped_whole(self):
        source = make_source({
            "character_declinedname": ({"guid": "189", "genitive": "Roshkosh"},),
            "character_spell": ({"spell": "10"},),
        })
        decisions = decide_character(source, SOURCE_INDEX, TARGET_INDEX, CHARACTER_ROW_TARGET, TARGET_TABLES)
        self.assertNotIn("character_declinedname", decisions.kept_by_table)
        self.assertEqual({row.table_name for row in decisions.written_rows if row.table_name == "character_declinedname"}, set())
        self.assertEqual(decisions.kept_by_table["character_spell"], 1)

    def test_kept_tables_are_reported_when_the_target_has_them(self):
        source = make_source({"character_declinedname": ({"guid": "189"},)})
        target_tables = TARGET_TABLES | {"character_declinedname"}
        decisions = decide_character(source, SOURCE_INDEX, TARGET_INDEX, CHARACTER_ROW_TARGET, target_tables)
        self.assertEqual(decisions.kept_by_table["character_declinedname"], 1)

    def test_target_columns_are_applied_to_written_rows(self):
        source = make_source({"character_spell": ({"spell": "10", "extra": "x"},)})
        decisions = decide_character(
            source,
            SOURCE_INDEX,
            TARGET_INDEX,
            CHARACTER_ROW_TARGET,
            TARGET_TABLES,
            target_columns_by_table={"character_spell": ("guid", "spell")},
        )
        spell_rows = [row for row in decisions.written_rows if row.table_name == "character_spell"]
        self.assertEqual(tuple(spell_rows), (RowToWrite("character_spell", {"spell": "10"}),))

    def test_a_tbc_only_item_column_is_omitted_for_a_wotlk_target(self):
        item_source = make_source({
            "item_instance": ({"guid": "1", "itemEntry": "6948", "itemTextId": "9"},),
            "character_inventory": ({"bag": "0", "item": "1"},),
        })
        item_decisions = decide_character(
            item_source,
            ITEM_SOURCE_INDEX,
            ITEM_TARGET_INDEX,
            CHARACTER_ROW_TARGET,
            TARGET_TABLES,
            target_columns_by_table={"item_instance": ("guid", "owner_guid", "itemEntry", "playedTime", "text")},
        )
        item_rows = [row for row in item_decisions.written_rows if row.table_name == "item_instance"]
        self.assertEqual(set(item_rows[0].columns), {"guid", "itemEntry"})

    def test_tbc_only_pet_columns_are_omitted_for_a_wotlk_target(self):
        pet_source = make_source({"character_pet": ({
            "id": "5",
            "owner": "189",
            "entry": "100",
            "name": "Boar",
            "loyaltypoints": "10",
            "loyalty": "2",
            "xpForNextLoyalty": "3",
            "trainpoint": "4",
            "teachspelldata": "data",
        },)})
        pet_decisions = decide_character(
            pet_source,
            PET_SOURCE_INDEX,
            PET_TARGET_INDEX,
            CHARACTER_ROW_TARGET,
            TARGET_TABLES,
            target_columns_by_table={"character_pet": ("id", "owner", "entry", "name")},
        )
        pet_rows = [row for row in pet_decisions.written_rows if row.table_name == "character_pet"]
        self.assertEqual(pet_rows[0].columns, {"id": "5", "owner": "189", "entry": "100", "name": "Boar"})

    def test_a_wotlk_action_row_keeps_the_active_spec_and_drops_the_spec_column(self):
        source = SourceCharacter.from_tables(
            SUMMARY,
            {"activeSpec": "1"},
            {"character_action": (
                {"button": "1", "action": "10", "type": "0", "spec": "0"},
                {"button": "1", "action": "10", "type": "0", "spec": "1"},
            )},
            inferred_column_types_by_table(),
        )
        decisions = decide_character(
            source,
            ACTION_SOURCE_INDEX,
            ACTION_TARGET_INDEX,
            CHARACTER_ROW_TARGET,
            TARGET_TABLES,
            target_columns_by_table={"character_action": ("guid", "button", "action", "type")},
        )
        action_rows = [row for row in decisions.written_rows if row.table_name == "character_action"]
        self.assertEqual(tuple(action_rows), (RowToWrite("character_action", {"button": "1", "action": "10", "type": "0"}),))

    def test_no_column_map_keeps_source_columns(self):
        source = make_source({"character_spell": ({"spell": "10", "extra": "x"},)})
        decisions = decide_character(source, SOURCE_INDEX, TARGET_INDEX, CHARACTER_ROW_TARGET, TARGET_TABLES, target_columns_by_table=None)
        spell_rows = [row for row in decisions.written_rows if row.table_name == "character_spell"]
        self.assertEqual(spell_rows[0].columns, {"spell": "10", "extra": "x"})

    def test_a_table_absent_from_the_column_map_keeps_its_columns(self):
        source = make_source({"character_spell": ({"spell": "10", "extra": "x"},)})
        decisions = decide_character(
            source,
            SOURCE_INDEX,
            TARGET_INDEX,
            CHARACTER_ROW_TARGET,
            TARGET_TABLES,
            target_columns_by_table={"characters": ("guid",)},
        )
        spell_rows = [row for row in decisions.written_rows if row.table_name == "character_spell"]
        self.assertEqual(spell_rows[0].columns, {"spell": "10", "extra": "x"})

    def test_a_table_the_source_lacks_is_not_reported(self):
        source = replace(
            make_source({"character_spell": ({"spell": "10"},)}),
            existing_tables=frozenset(PLANNED_TABLES) - {"character_declinedname"},
        )
        target_tables = TARGET_TABLES | {"character_declinedname"}
        decisions = decide_character(source, SOURCE_INDEX, TARGET_INDEX, CHARACTER_ROW_TARGET, target_tables)
        self.assertNotIn("character_declinedname", decisions.tables)
        self.assertNotIn("character_declinedname", decisions.kept_by_table)
        self.assertEqual(decisions.kept_by_table["character_spell"], 1)
        self.assertEqual(decisions.kept_by_table["characters"], 1)
        self.assertEqual(decisions.kept_by_table["character_homebind"], 1)
