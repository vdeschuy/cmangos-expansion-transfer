"""Tests for rendering and running the copy's inserts."""

import unittest

from cmangos_expansion_transfer.apply.target_identifiers import TargetIdentifiers
from cmangos_expansion_transfer.apply.write import (
    build_write_plan,
    render_insert,
    require_transactional_engines,
    write_character,
)
from cmangos_expansion_transfer.db import sql_text_literal
from cmangos_expansion_transfer.errors import DbError, ValidationError
from cmangos_expansion_transfer.plan.decisions import RowToWrite

IDENTIFIERS = TargetIdentifiers(source_guid=189, character=501, items={11: 901}, item_texts={31: 41}, pets={5: 8})


class RecordingClient:
    def __init__(self, committed_rows=(("501",),), error=None):
        self.committed_rows = list(committed_rows)
        self.error = error
        self.scripts = []
        self.queries = []

    def execute_script(self, database, script):
        if self.error is not None:
            raise self.error
        self.scripts.append((database, script))

    def query(self, database, sql):
        self.queries.append(sql)
        return self.committed_rows


class RenderInsertTest(unittest.TestCase):
    def test_values_are_encoded_and_columns_quoted(self):
        row = RowToWrite("characters", {"guid": "501", "name": "Roshkosh"})
        self.assertEqual(
            render_insert(row),
            f"INSERT INTO `characters` (`guid`, `name`) VALUES ({sql_text_literal('501')}, {sql_text_literal('Roshkosh')});",
        )

    def test_none_is_sql_null(self):
        row = RowToWrite("characters", {"deleteInfos_Name": None})
        self.assertEqual(render_insert(row), "INSERT INTO `characters` (`deleteInfos_Name`) VALUES (NULL);")

    def test_the_text_null_is_a_value_in_a_not_null_column(self):
        row = RowToWrite("characters", {"name": "NULL"})
        self.assertEqual(render_insert(row), f"INSERT INTO `characters` (`name`) VALUES ({sql_text_literal('NULL')});")

    def test_a_row_without_columns_is_refused(self):
        with self.assertRaises(ValidationError):
            render_insert(RowToWrite("characters", {}))


class BuildWritePlanTest(unittest.TestCase):
    def test_rows_are_ordered_and_counted_by_table(self):
        rows = (
            RowToWrite("item_instance", {"guid": "11", "owner_guid": "189"}),
            RowToWrite("characters", {"guid": "189", "name": "Roshkosh"}),
        )
        plan = build_write_plan(rows, IDENTIFIERS)
        self.assertEqual(plan.rows_by_table, {"characters": 1, "item_instance": 1})
        self.assertIn("INSERT INTO `characters`", plan.statements[0])
        self.assertIn("INSERT INTO `item_instance`", plan.statements[1])

    def test_the_identifiers_are_applied_before_rendering(self):
        rows = (RowToWrite("characters", {"guid": "189"}),)
        plan = build_write_plan(rows, IDENTIFIERS)
        self.assertIn(sql_text_literal("501"), plan.statements[0])
        self.assertNotIn(sql_text_literal("189"), plan.statements[0])


class RequireTransactionalEnginesTest(unittest.TestCase):
    def test_innodb_tables_pass(self):
        require_transactional_engines({"characters": "InnoDB", "item_instance": "InnoDB"}, ("characters", "item_instance"))

    def test_a_myisam_table_is_refused(self):
        with self.assertRaises(ValidationError) as caught:
            require_transactional_engines({"characters": "MyISAM"}, ("characters",))
        self.assertIn("characters: the table is MyISAM", str(caught.exception))

    def test_a_missing_table_is_refused(self):
        with self.assertRaises(ValidationError) as caught:
            require_transactional_engines({}, ("characters",))
        self.assertIn("has no such table", str(caught.exception))


class WriteCharacterTest(unittest.TestCase):
    def make_plan(self):
        return build_write_plan((RowToWrite("characters", {"guid": "189"}),), IDENTIFIERS)

    def test_the_script_is_one_transaction_and_the_commit_is_proved(self):
        client = RecordingClient()
        write_character(client, "classiccharacters", self.make_plan())
        database, script = client.scripts[0]
        self.assertEqual(database, "classiccharacters")
        self.assertTrue(script.startswith("START TRANSACTION;\n"))
        self.assertTrue(script.endswith("\nCOMMIT;\n"))
        self.assertEqual(client.queries, ["SELECT guid FROM characters WHERE guid = 501"])

    def test_a_failing_client_stops_before_the_check(self):
        client = RecordingClient(error=DbError("classic classiccharacters: ERROR 1146"))
        with self.assertRaises(DbError):
            write_character(client, "classiccharacters", self.make_plan())
        self.assertEqual(client.queries, [])

    def test_a_missing_character_after_the_commit_is_refused(self):
        client = RecordingClient(committed_rows=())
        with self.assertRaises(ValidationError) as caught:
            write_character(client, "classiccharacters", self.make_plan())
        self.assertIn("not in the target after the commit", str(caught.exception))


class TypedValueTest(unittest.TestCase):
    def test_numbers_render_bare_and_none_renders_null(self):
        row = RowToWrite("characters", {"level": 60, "health": 1.5, "deleteDate": None, "name": "Roshkosh"})
        statement = render_insert(row)
        self.assertIn("VALUES (60, 1.5, NULL, CONVERT(X'", statement)
        self.assertNotIn("'60'", statement)

    def test_bytes_render_as_a_hex_literal(self):
        row = RowToWrite("characters", {"blob": b"\x00\x01"})
        self.assertIn("X'0001'", render_insert(row))
