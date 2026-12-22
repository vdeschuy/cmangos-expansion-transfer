"""Tests for typed rows and the column-type conversion."""

import unittest
from dataclasses import dataclass

from cmangos_expansion_transfer.errors import ValidationError
from cmangos_expansion_transfer.rows import TableRow, convert_value


@dataclass(frozen=True)
class SpellRow(TableRow):
    table_name = "character_spell"
    column_names = {"item_entry": "itemEntry"}

    guid: int | None = None
    spell: int | None = None
    active: int | None = None
    item_entry: int | None = None


class ConvertValueTest(unittest.TestCase):
    def test_an_integer_column_becomes_a_number(self):
        self.assertEqual(convert_value("t", "c", "60", "int", False), 60)

    def test_a_nullable_null_becomes_none(self):
        self.assertIsNone(convert_value("t", "c", "NULL", "int", True))

    def test_a_non_nullable_column_keeps_the_word_null(self):
        self.assertEqual(convert_value("t", "c", "NULL", "varchar", False), "NULL")

    def test_a_decimal_stays_text(self):
        self.assertEqual(convert_value("t", "c", "12.50", "decimal", False), "12.50")

    def test_a_float_column_becomes_a_float(self):
        self.assertEqual(convert_value("t", "c", "1.5", "double", False), 1.5)

    def test_a_value_that_does_not_fit_names_the_column(self):
        with self.assertRaises(ValidationError) as caught:
            convert_value("characters", "level", "sixty", "int", False)
        self.assertIn("characters.level", str(caught.exception))

    def test_a_binary_column_is_refused(self):
        with self.assertRaises(ValidationError) as caught:
            convert_value("t", "c", "raw", "blob", False)
        self.assertIn("binary columns are not supported", str(caught.exception))


class TableRowTest(unittest.TestCase):
    def test_typed_fields_are_converted_and_the_whole_row_is_kept(self):
        row = SpellRow.from_values(
            {"guid": "189", "spell": "10", "active": "1", "itemEntry": "6948", "extra": "carried"},
            {"guid": "int", "spell": "int", "active": "tinyint", "itemEntry": "int", "extra": "varchar"},
        )
        self.assertEqual((row.guid, row.spell, row.active, row.item_entry), (189, 10, 1, 6948))
        self.assertEqual(row.values["extra"], "carried")

    def test_a_partial_row_leaves_its_absent_fields_at_none(self):
        row = SpellRow.from_values({"guid": "189"}, {"guid": "int"})
        self.assertEqual(row.guid, 189)
        self.assertIsNone(row.spell)
        self.assertEqual(row.values, {"guid": "189"})


if __name__ == "__main__":
    unittest.main()
