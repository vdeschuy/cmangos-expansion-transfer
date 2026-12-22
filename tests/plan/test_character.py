"""Tests for reading the source character."""

import unittest
from unittest import mock

import cmangos_expansion_transfer.plan.character as character_module
from tests.typed_fixtures import inferred_column_types_by_table
from dataclasses import fields
from typing import get_origin, get_type_hints

from cmangos_expansion_transfer.plan.character import CHILD_TABLE_FIELDS
from cmangos_expansion_transfer.plan.character import OWNER_KEYED_TABLES, PET_CHILD_TABLES, PLANNED_TABLES, CharacterSummary, SourceCharacter, read_character_summary, read_source_character
from cmangos_expansion_transfer.plan.rows import ROW_CLASS_BY_TABLE
from cmangos_expansion_transfer.errors import ValidationError
from cmangos_expansion_transfer.plan.content import used_world_ids_by_category


class FakeClient:
    def __init__(self, rows):
        self.rows = rows
        self.database = None
        self.sql = None

    def query(self, database, sql):
        self.database = database
        self.sql = sql
        return self.rows


class ReadCharacterTest(unittest.TestCase):
    def test_returns_the_matching_character(self):
        client = FakeClient([["42", "Roshkosh", "3", "60", "7", "4", "0"]])
        summary = read_character_summary(client, "tbccharacters", "roshkosh")
        self.assertEqual(summary, CharacterSummary(guid=42, name="Roshkosh", account=3, level=60, race=7, class_id=4, online=False))
        self.assertEqual(client.database, "tbccharacters")
        self.assertIn("CONVERT(X'", client.sql)
        self.assertNotIn("'roshkosh'", client.sql)

    def test_missing_name_is_named(self):
        with self.assertRaises(ValidationError) as caught:
            read_character_summary(FakeClient([]), "tbccharacters", "Ghost")
        self.assertIn("'Ghost'", str(caught.exception))

    def test_two_matches_name_both(self):
        rows = [["42", "Roshkosh", "3", "60", "7", "4", "0"], ["43", "ROSHKOSH", "4", "60", "7", "4", "0"]]
        with self.assertRaises(ValidationError) as caught:
            read_character_summary(FakeClient(rows), "tbccharacters", "Roshkosh")
        message = str(caught.exception)
        self.assertIn("Roshkosh", message)
        self.assertIn("ROSHKOSH", message)

    def test_online_flag_is_read(self):
        summary = read_character_summary(FakeClient([["42", "Roshkosh", "3", "60", "7", "4", "1"]]), "tbccharacters", "Roshkosh")
        self.assertTrue(summary.online)


SUMMARY = CharacterSummary(guid=189, name="Roshkosh", account=26, level=60, race=7, class_id=4, online=False)
ALL_TABLES = frozenset({*CHILD_TABLE_FIELDS, "characters"})


class ReadSourceCharacterTest(unittest.TestCase):
    @mock.patch.object(character_module, "read_existing_tables", return_value=ALL_TABLES)
    @mock.patch.object(character_module, "read_column_types_by_table", return_value={})
    @mock.patch.object(character_module, "read_table_rows_for_ids", return_value=())
    @mock.patch.object(character_module, "read_table_rows")
    def test_reads_the_character_row_and_every_child_table(self, read_table_rows, read_rows_for_ids, read_column_types_by_table, read_existing_tables):
        def rows_for_table(client, database, table_name, key_column, key_value):
            if table_name == "characters":
                return ({"guid": "189"},)
            if table_name == "item_instance":
                return ({"guid": "5", "itemTextId": "77"},)
            if table_name == "character_pet":
                return ({"id": "12"},)
            return ()

        read_table_rows.side_effect = rows_for_table
        source = read_source_character(mock.Mock(), "tbccharacters", SUMMARY)
        self.assertEqual(source.character.values, {"guid": "189"})
        self.assertEqual(source.existing_tables, ALL_TABLES)
        filled_fields = {
            row_field.name
            for row_field in fields(source)
            if isinstance(getattr(source, row_field.name), tuple)
        }
        self.assertEqual(filled_fields, set(CHILD_TABLE_FIELDS.values()))
        owner_calls = {call.args[2]: call.args[3] for call in read_table_rows.call_args_list if call.args[2] in dict(OWNER_KEYED_TABLES)}
        self.assertEqual(owner_calls, dict(OWNER_KEYED_TABLES))
        pet_calls = [call for call in read_rows_for_ids.call_args_list if call.args[2] in PET_CHILD_TABLES]
        self.assertEqual(len(pet_calls), len(PET_CHILD_TABLES))
        self.assertTrue(all(set(call.args[4]) == {12} for call in pet_calls))
        text_calls = [call for call in read_rows_for_ids.call_args_list if call.args[2] == "item_text"]
        self.assertEqual(set(text_calls[0].args[4]), {77})

    @mock.patch.object(character_module, "read_existing_tables")
    @mock.patch.object(character_module, "read_column_types_by_table", return_value={})
    @mock.patch.object(character_module, "read_table_rows_for_ids", return_value=())
    @mock.patch.object(character_module, "read_table_rows")
    def test_tables_the_source_lacks_are_not_queried(self, read_table_rows, read_rows_for_ids, read_column_types_by_table, read_existing_tables):
        existing_tables = frozenset({"characters", "character_spell", "item_instance", "character_pet", "item_text"})
        read_existing_tables.return_value = existing_tables

        def rows_for_table(client, database, table_name, key_column, key_value):
            if table_name == "characters":
                return ({"guid": "189"},)
            if table_name == "item_instance":
                return ({"guid": "5", "itemTextId": "77"},)
            return ()

        read_table_rows.side_effect = rows_for_table
        client = mock.Mock()
        source = read_source_character(client, "classiccharacters", SUMMARY)
        read_existing_tables.assert_called_once_with(client, "classiccharacters", PLANNED_TABLES)
        self.assertEqual(set(read_column_types_by_table.call_args.args[2]), existing_tables)
        queried_tables = {call.args[2] for call in read_table_rows.call_args_list}
        self.assertEqual(queried_tables, {"characters", "character_spell", "item_instance", "character_pet"})
        read_rows_tables = {call.args[2] for call in read_rows_for_ids.call_args_list}
        self.assertEqual(read_rows_tables, {"item_text"})
        self.assertEqual(set(read_rows_for_ids.call_args.args[4]), {77})
        for table_name in ("character_declinedname", "character_pet_declinedname", "character_queststatus_daily", "character_queststatus_monthly"):
            self.assertNotIn(table_name, queried_tables)
            self.assertEqual(getattr(source, CHILD_TABLE_FIELDS[table_name]), ())
        self.assertEqual(source.existing_tables, existing_tables)

    @mock.patch.object(character_module, "read_table_rows_for_ids", return_value=())
    @mock.patch.object(character_module, "read_table_rows", return_value=())
    def test_missing_character_row_is_reported(self, read_table_rows, read_rows_for_ids):
        with self.assertRaises(ValidationError) as caught:
            read_source_character(mock.Mock(), "tbccharacters", SUMMARY)
        message = str(caught.exception)
        self.assertIn("Roshkosh", message)
        self.assertIn("189", message)


class SourceCharacterAnnotationTest(unittest.TestCase):
    def test_every_child_field_names_the_row_class_of_its_table(self):
        hints = get_type_hints(SourceCharacter)
        for table_name, field_name in CHILD_TABLE_FIELDS.items():
            row_class = ROW_CLASS_BY_TABLE[table_name]
            self.assertEqual(hints[field_name], tuple[row_class, ...], field_name)

    def test_every_tuple_field_has_a_table(self):
        tuple_fields = {name for name, hint in get_type_hints(SourceCharacter).items() if get_origin(hint) is tuple}
        self.assertEqual(tuple_fields, set(CHILD_TABLE_FIELDS.values()))


class ReferencedWorldIdsTest(unittest.TestCase):
    def test_items_quests_and_creatures_are_collected(self):
        source = SourceCharacter.from_tables(SUMMARY, {"ammoId": "3030"}, {
            "item_instance": ({"itemEntry": "6948"}, {"itemEntry": "999"}),
            "character_queststatus": ({"quest": "1"},),
            "character_queststatus_daily": ({"quest": "2"},),
            "character_pet": ({"entry": "100"},),
        }, inferred_column_types_by_table())
        self.assertEqual(
            used_world_ids_by_category(source),
            {"item": frozenset({6948, 999, 3030}), "quest": frozenset({1, 2}), "creature": frozenset({100})},
        )

    def test_item_action_buttons_contribute_item_ids(self):
        source = SourceCharacter.from_tables(
            SUMMARY,
            {},
            {"character_action": ({"type": "128", "action": "13446"}, {"type": "0", "action": "10"})},
            inferred_column_types_by_table(),
        )
        self.assertEqual(used_world_ids_by_category(source)["item"], frozenset({13446}))

    def test_no_references_give_empty_categories(self):
        source = SourceCharacter.from_tables(SUMMARY, {}, {}, inferred_column_types_by_table())
        self.assertEqual(used_world_ids_by_category(source), {"item": frozenset(), "quest": frozenset(), "creature": frozenset()})
