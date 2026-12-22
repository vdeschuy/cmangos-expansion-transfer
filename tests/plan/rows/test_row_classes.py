"""Tests for the row classes and their registry."""

import unittest
from dataclasses import fields

from cmangos_expansion_transfer.errors import ValidationError
from cmangos_expansion_transfer.plan.character import PLANNED_TABLES
from cmangos_expansion_transfer.plan.rows import ROW_CLASS_BY_TABLE, TABLE_ROW_CLASSES, CharacterSpellRow, ItemInstanceRow


class RowRegistryTest(unittest.TestCase):
    def test_every_planned_table_has_exactly_one_row_class(self):
        self.assertEqual(set(ROW_CLASS_BY_TABLE), set(PLANNED_TABLES))
        self.assertEqual(len(TABLE_ROW_CLASSES), len(ROW_CLASS_BY_TABLE))

    def test_each_class_names_its_table_and_can_be_built(self):
        for row_class in TABLE_ROW_CLASSES:
            self.assertTrue(row_class.table_name)
            self.assertTrue(fields(row_class), row_class.__name__)


class RowClassTest(unittest.TestCase):
    def test_camel_case_columns_map_to_named_fields(self):
        row = ItemInstanceRow.from_values(
            {
                "guid": "9001",
                "itemEntry": "1000",
                "randomPropertyId": "20",
                "enchantments": "0 0 0",
                "creatorGuid": "0",
                "giftCreatorGuid": "0",
                "itemTextId": "7000",
            },
            {"guid": "int", "itemEntry": "int", "randomPropertyId": "int", "enchantments": "text", "creatorGuid": "int", "giftCreatorGuid": "int", "itemTextId": "int"},
        )
        self.assertEqual((row.item_entry, row.random_property_id, row.item_text_id), (1000, 20, 7000))
        self.assertEqual(row["itemEntry"], "1000")

    def test_a_malformed_packed_list_names_the_column(self):
        with self.assertRaises(ValidationError) as caught:
            ItemInstanceRow.from_values({"enchantments": "not numbers"}, {"enchantments": "text"})
        self.assertIn("item_instance.enchantments", str(caught.exception))

    def test_a_row_still_behaves_as_a_mapping(self):
        row = CharacterSpellRow.from_values({"guid": "189", "spell": "10", "extra": "kept"}, {"guid": "int", "spell": "int"})
        self.assertEqual(dict(row), {"guid": "189", "spell": "10", "extra": "kept"})
        self.assertEqual(row.get("extra"), "kept")


if __name__ == "__main__":
    unittest.main()
