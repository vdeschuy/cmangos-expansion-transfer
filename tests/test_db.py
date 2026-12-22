"""Tests for the database client layer."""

import os
import subprocess
import unittest
from pathlib import Path
from unittest import mock

from cmangos_expansion_transfer.config import StackConfig
from cmangos_expansion_transfer.expansion import Expansion
from cmangos_expansion_transfer.db import (
    ColumnType,
    read_column_types_by_table,
    DatabaseClient,
    find_dump_client,
    find_mysql_client,
    read_existing_tables,
    read_column_names_by_table,
    read_table_engines,
    read_table_rows,
    read_table_rows_for_ids,
    sql_text_literal,
)
from cmangos_expansion_transfer.errors import DbError


class FakeRunner:
    """Stand-in for subprocess.run that records the command."""

    def __init__(self, stdout="", stderr="", returncode=0, error=None):
        self.stdout = stdout
        self.stderr = stderr
        self.returncode = returncode
        self.error = error
        self.command = None

    def __call__(self, command, **kwargs):
        self.command = command
        self.input = kwargs.get("input")
        self.encoding = kwargs.get("encoding")
        self.timeout = kwargs.get("timeout")
        if self.error is not None:
            raise self.error
        return subprocess.CompletedProcess(command, self.returncode, self.stdout, self.stderr)


def make_stack(**overrides) -> StackConfig:
    values = {
        "expansion": Expansion.TBC,
        "host": "127.0.0.1",
        "port": 3306,
        "user": "mangos",
        "password": "secret",
        "characters_db": "tbccharacters",
        "world_db": "tbcmangos",
        "realmd_db": "tbcrealmd",
        "core_path": Path("/srv/core"),
        "dbc_path": Path("/srv/dbc"),
    }
    values.update(overrides)
    return StackConfig(**values)


class FindClientTest(unittest.TestCase):
    def test_explicit_path_wins(self):
        self.assertEqual(find_mysql_client("/opt/bin/mysql"), "/opt/bin/mysql")

    @mock.patch("cmangos_expansion_transfer.db.shutil.which")
    def test_prefers_mariadb(self, which):
        which.side_effect = lambda name: f"/usr/bin/{name}"
        self.assertEqual(find_mysql_client(None), "/usr/bin/mariadb")

    @mock.patch("cmangos_expansion_transfer.db.shutil.which")
    def test_falls_back_to_mysql(self, which):
        which.side_effect = lambda name: ("/usr/bin/mysql" if name == "mysql" else None)
        self.assertEqual(find_mysql_client(None), "/usr/bin/mysql")

    @mock.patch("cmangos_expansion_transfer.db.shutil.which", return_value=None)
    def test_raises_when_no_client_exists(self, which):
        with self.assertRaises(DbError) as caught:
            find_mysql_client(None)
        self.assertIn("no MySQL client found", str(caught.exception))


class FindDumpClientTest(unittest.TestCase):
    def test_explicit_path_wins(self):
        self.assertEqual(find_dump_client("/opt/bin/mysqldump"), "/opt/bin/mysqldump")

    @mock.patch("cmangos_expansion_transfer.db.shutil.which")
    def test_prefers_mariadb_dump(self, which):
        which.side_effect = lambda name: f"/usr/bin/{name}"
        self.assertEqual(find_dump_client(None), "/usr/bin/mariadb-dump")

    @mock.patch("cmangos_expansion_transfer.db.shutil.which")
    def test_falls_back_to_mysqldump(self, which):
        which.side_effect = lambda name: ("/usr/bin/mysqldump" if name == "mysqldump" else None)
        self.assertEqual(find_dump_client(None), "/usr/bin/mysqldump")

    @mock.patch("cmangos_expansion_transfer.db.shutil.which", return_value=None)
    def test_raises_when_no_dump_client_exists(self, which):
        with self.assertRaises(DbError) as caught:
            find_dump_client(None)
        self.assertIn("no MySQL dump client found", str(caught.exception))


class DefaultsFileTest(unittest.TestCase):
    def test_defaults_file_holds_credentials_and_is_removed(self):
        with DatabaseClient(make_stack(), "/usr/bin/mariadb") as client:
            path = client.defaults_path
            text = path.read_text(encoding="utf-8")
            self.assertIn("[client]", text)
            self.assertIn('host="127.0.0.1"', text)
            self.assertIn("port=3306", text)
            self.assertIn('user="mangos"', text)
            self.assertIn('password="secret"', text)
        self.assertFalse(path.exists())

    @unittest.skipUnless(os.name == "posix", "POSIX file modes are not available on this platform")
    def test_defaults_file_mode_is_private(self):
        with DatabaseClient(make_stack(), "/usr/bin/mariadb") as client:
            self.assertEqual(client.defaults_path.stat().st_mode & 0o777, 0o600)

    def test_quotes_and_backslashes_are_escaped(self):
        with DatabaseClient(make_stack(password='a"b\\c'), "/usr/bin/mariadb") as client:
            text = client.defaults_path.read_text(encoding="utf-8")
        self.assertIn('password="a\\"b\\\\c"', text)


class QueryTest(unittest.TestCase):
    def test_command_uses_the_defaults_file_and_no_password(self):
        runner = FakeRunner()
        with DatabaseClient(make_stack(password="s3cret"), "/usr/bin/mariadb", runner=runner) as client:
            client.query("tbccharacters", "SELECT 1")
            self.assertIn(f"--defaults-extra-file={client.defaults_path}", runner.command)
        self.assertEqual(runner.command[0], "/usr/bin/mariadb")
        self.assertNotIn("s3cret", " ".join(runner.command))
        self.assertEqual(runner.command[-3:], ["tbccharacters", "-e", "SELECT 1"])

    def test_the_query_command_asks_for_utf8(self):
        runner = FakeRunner()
        with DatabaseClient(make_stack(), "/usr/bin/mariadb", runner=runner) as client:
            client.query("tbccharacters", "SELECT 1")
        self.assertIn("--default-character-set=utf8", runner.command)
        self.assertEqual(runner.encoding, "utf-8")

    def test_escaped_tabs_and_newlines_stay_inside_their_value(self):
        runner = FakeRunner(stdout="1\tline1\\nline2\\tend\\\\back\n")
        with DatabaseClient(make_stack(), "/usr/bin/mariadb", runner=runner) as client:
            rows = client.query("tbccharacters", "SELECT guid, text FROM item_text")
        self.assertEqual(rows, [["1", "line1\nline2\tend\\back"]])
        self.assertNotIn("--raw", runner.command)

    def test_rows_are_split_on_tabs(self):
        runner = FakeRunner(stdout="1\tAlice\n2\tBob\n")
        with DatabaseClient(make_stack(), "/usr/bin/mariadb", runner=runner) as client:
            rows = client.query("tbccharacters", "SELECT guid, name FROM characters")
        self.assertEqual(rows, [["1", "Alice"], ["2", "Bob"]])

    def test_non_zero_exit_names_the_stack_and_database(self):
        runner = FakeRunner(stderr="ERROR 1045: Access denied\n", returncode=1)
        with DatabaseClient(make_stack(), "/usr/bin/mariadb", runner=runner) as client:
            with self.assertRaises(DbError) as caught:
                client.query("tbccharacters", "SELECT 1")
        message = str(caught.exception)
        self.assertIn("tbc tbccharacters", message)
        self.assertIn("ERROR 1045", message)

    def test_timeout_is_reported(self):
        runner = FakeRunner(error=subprocess.TimeoutExpired("mariadb", 10))
        with DatabaseClient(make_stack(), "/usr/bin/mariadb", runner=runner) as client:
            with self.assertRaises(DbError) as caught:
                client.query("tbccharacters", "SELECT 1")
        self.assertIn("timed out", str(caught.exception))


class ExecuteScriptTest(unittest.TestCase):
    def test_the_script_goes_on_stdin_without_a_statement_argument(self):
        runner = FakeRunner()
        script = "START TRANSACTION;\nUPDATE characters SET level = 60;\nCOMMIT;"
        with DatabaseClient(make_stack(), "/usr/bin/mariadb", runner=runner) as client:
            client.execute_script("tbccharacters", script)
        self.assertEqual(runner.input, script)
        self.assertEqual(runner.timeout, 120)
        self.assertNotIn("-e", runner.command)
        self.assertEqual(runner.command[-1], "tbccharacters")

    def test_the_script_command_asks_for_utf8(self):
        runner = FakeRunner()
        with DatabaseClient(make_stack(), "/usr/bin/mariadb", runner=runner) as client:
            client.execute_script("tbccharacters", "START TRANSACTION;")
        self.assertIn("--default-character-set=utf8", runner.command)
        self.assertEqual(runner.encoding, "utf-8")

    def test_a_failing_script_names_the_database_and_the_client_message(self):
        runner = FakeRunner(stderr="ERROR 1146: Table missing\n", returncode=1)
        with DatabaseClient(make_stack(), "/usr/bin/mariadb", runner=runner) as client:
            with self.assertRaises(DbError) as caught:
                client.execute_script("tbccharacters", "START TRANSACTION;")
        self.assertIn("tbc tbccharacters: ERROR 1146", str(caught.exception))

    def test_a_script_timeout_names_the_wait(self):
        runner = FakeRunner(error=subprocess.TimeoutExpired("mariadb", 120))
        with DatabaseClient(make_stack(), "/usr/bin/mariadb", runner=runner) as client:
            with self.assertRaises(DbError) as caught:
                client.execute_script("tbccharacters", "START TRANSACTION;")
        self.assertIn("timed out after 120 seconds", str(caught.exception))


class ReadExistingTablesTest(unittest.TestCase):
    def test_the_present_tables_are_returned_by_name(self):
        runner = FakeRunner(stdout="characters\ncharacter_pet\n")
        with DatabaseClient(make_stack(), "/usr/bin/mariadb", runner=runner) as client:
            tables = read_existing_tables(client, "tbccharacters", ("characters", "character_declinedname", "character_pet"))
        self.assertEqual(tables, frozenset({"characters", "character_pet"}))

    def test_the_query_does_not_ask_for_the_engine(self):
        runner = FakeRunner(stdout="characters\n")
        with DatabaseClient(make_stack(), "/usr/bin/mariadb", runner=runner) as client:
            read_existing_tables(client, "tbccharacters", ("characters",))
        self.assertNotIn("ENGINE", runner.command[-1])

    def test_no_tables_means_no_query(self):
        runner = FakeRunner()
        with DatabaseClient(make_stack(), "/usr/bin/mariadb", runner=runner) as client:
            self.assertEqual(read_existing_tables(client, "tbccharacters", ()), frozenset())
        self.assertIsNone(runner.command)


class ReadTableEnginesTest(unittest.TestCase):
    def test_the_engines_are_returned_by_table(self):
        runner = FakeRunner(stdout="characters\tInnoDB\nitem_instance\tInnoDB\n")
        with DatabaseClient(make_stack(), "/usr/bin/mariadb", runner=runner) as client:
            engines = read_table_engines(client, "tbccharacters", ("characters", "item_instance"))
        self.assertEqual(engines, {"characters": "InnoDB", "item_instance": "InnoDB"})

    def test_no_tables_means_no_query(self):
        runner = FakeRunner()
        with DatabaseClient(make_stack(), "/usr/bin/mariadb", runner=runner) as client:
            self.assertEqual(read_table_engines(client, "tbccharacters", ()), {})
        self.assertIsNone(runner.command)


class QueryWithColumnsTest(unittest.TestCase):
    def test_the_header_line_names_the_columns(self):
        runner = FakeRunner(stdout="guid\tname\n1\tAlice\n")
        with DatabaseClient(make_stack(), "/usr/bin/mariadb", runner=runner) as client:
            column_names, rows = client._query_with_columns("tbccharacters", "SELECT guid, name FROM characters")
        self.assertEqual(column_names, ("guid", "name"))
        self.assertEqual(rows, [["1", "Alice"]])
        self.assertNotIn("--skip-column-names", runner.command)

    def test_an_empty_result_has_columns_but_no_rows(self):
        runner = FakeRunner(stdout="guid\tname\n")
        with DatabaseClient(make_stack(), "/usr/bin/mariadb", runner=runner) as client:
            column_names, rows = client._query_with_columns("tbccharacters", "SELECT guid, name FROM characters")
        self.assertEqual(column_names, ("guid", "name"))
        self.assertEqual(rows, [])


class SqlTextLiteralTest(unittest.TestCase):
    def test_encodes_plain_text(self):
        self.assertEqual(sql_text_literal("Roshkosh"), "CONVERT(X'526f73686b6f7368' USING utf8)")

    def test_encodes_a_quote_without_leaving_it(self):
        self.assertIn("4f27427269656e", sql_text_literal("O'Brien"))

    def test_encodes_non_ascii_text(self):
        self.assertEqual(sql_text_literal("Épée"), "CONVERT(X'c38970c3a965' USING utf8)")

    def test_encodes_the_empty_string(self):
        self.assertEqual(sql_text_literal(""), "CONVERT(X'' USING utf8)")


class TableClient:
    def __init__(self, column_names, rows):
        self.column_names = column_names
        self.rows = rows
        self.queries = []

    def _query_with_columns(self, database, sql):
        self.queries.append(sql)
        return tuple(self.column_names), self.rows


class ReadTableRowsTest(unittest.TestCase):
    def test_returns_rows_keyed_by_column_name(self):
        client = TableClient(["guid", "spell", "active"], [["189", "133", "1"], ["189", "1752", "0"]])
        rows = read_table_rows(client, "tbccharacters", "character_spell", "guid", 189)
        self.assertEqual(rows, ({"guid": "189", "spell": "133", "active": "1"}, {"guid": "189", "spell": "1752", "active": "0"}))
        self.assertEqual(len(client.queries), 1)
        self.assertIn("guid = 189", client.queries[0])

    def test_empty_table_returns_no_rows(self):
        client = TableClient(["guid"], [])
        self.assertEqual(read_table_rows(client, "tbccharacters", "character_spell", "guid", 189), ())

    def test_one_query_reads_the_rows_and_their_columns(self):
        client = TableClient(["guid", "spell"], [["189", "133"]])
        read_table_rows(client, "tbccharacters", "character_spell", "guid", 189)
        self.assertEqual(len(client.queries), 1)
        self.assertIn("SELECT *", client.queries[0])


class ReadTableRowsForIdsTest(unittest.TestCase):
    def test_returns_rows_for_the_sorted_ids(self):
        client = TableClient(["id", "text"], [["7", "hello"], ["3", "bye"]])
        rows = read_table_rows_for_ids(client, "tbccharacters", "item_text", "id", {7, 3})
        self.assertEqual(rows, ({"id": "7", "text": "hello"}, {"id": "3", "text": "bye"}))
        self.assertEqual(len(client.queries), 1)
        self.assertIn("IN (3, 7)", client.queries[0])

    def test_no_ids_makes_no_query(self):
        client = TableClient([], [])
        self.assertEqual(read_table_rows_for_ids(client, "tbccharacters", "item_text", "id", set()), ())
        self.assertEqual(client.queries, [])


class ReadColumnNamesByTableTest(unittest.TestCase):
    def test_columns_are_grouped_by_table(self):
        class FakeClient:
            def query(self, database, sql):
                self.sql = sql
                return [["characters", "guid"], ["characters", "name"], ["character_pet", "id"]]

        client = FakeClient()
        columns = read_column_names_by_table(client, "wotlkcharacters", ["characters", "character_pet"])
        self.assertEqual(columns, {"characters": ("guid", "name"), "character_pet": ("id",)})
        self.assertIn("ORDINAL_POSITION", client.sql)

    def test_a_missing_table_has_no_columns(self):
        class FakeClient:
            def query(self, database, sql):
                return [["characters", "guid"]]

        columns = read_column_names_by_table(FakeClient(), "wotlkcharacters", ["characters", "character_pet"])
        self.assertEqual(columns, {"characters": ("guid",), "character_pet": ()})

    def test_no_tables_means_no_query(self):
        class FakeClient:
            def query(self, database, sql):
                raise AssertionError("no query expected")

        self.assertEqual(read_column_names_by_table(FakeClient(), "wotlkcharacters", ()), {})


if __name__ == "__main__":
    unittest.main()


class ReadColumnTypesTest(unittest.TestCase):
    def test_every_column_type_and_nullability_is_parsed_in_one_query(self):
        class FakeClient:
            def __init__(self):
                self.queries = []

            def query(self, database, sql):
                self.queries.append(sql)
                return [
                    ["characters", "guid", "int", "NO"],
                    ["characters", "deleteDate", "datetime", "YES"],
                    ["character_spell", "spell", "int", "NO"],
                ]

        client = FakeClient()
        types_by_table = read_column_types_by_table(client, "classiccharacters", ["characters", "character_spell"])
        self.assertEqual(types_by_table["characters"]["guid"], ColumnType(data_type="int", is_nullable=False))
        self.assertEqual(types_by_table["characters"]["deleteDate"], ColumnType(data_type="datetime", is_nullable=True))
        self.assertEqual(types_by_table["character_spell"]["spell"], ColumnType(data_type="int", is_nullable=False))
        self.assertEqual(len(client.queries), 1)

    def test_no_tables_means_no_query(self):
        class FakeClient:
            def query(self, database, sql):
                raise AssertionError("no query expected")

        self.assertEqual(read_column_types_by_table(FakeClient(), "db", []), {})
