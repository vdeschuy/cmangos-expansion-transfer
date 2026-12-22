"""Tests for schema version expectations."""

import tempfile
import unittest
from pathlib import Path

from cmangos_expansion_transfer.config import StackConfig
from cmangos_expansion_transfer.expansion import Expansion
from cmangos_expansion_transfer.errors import ValidationError
from cmangos_expansion_transfer.validate.schema import (
    SchemaVersions,
    VersionExpectations,
    determine_version_expectations,
    read_versions,
    require_current_versions,
)


def make_stack(core_path: Path, expansion: Expansion = Expansion.TBC) -> StackConfig:
    return StackConfig(
        expansion=expansion,
        host="127.0.0.1",
        port=3306,
        user="mangos",
        password="secret",
        characters_db="characters",
        world_db="mangos",
        realmd_db="realmd",
        core_path=core_path,
        dbc_path=core_path / "dbc",
    )


def write_updates(root: Path, folder: str, names: list[str]) -> None:
    directory = root / "sql" / "updates" / folder
    directory.mkdir(parents=True)
    for name in names:
        (directory / name).write_text("-- update\n", encoding="utf-8")


def write_full_core(root: Path) -> None:
    write_updates(root, "characters", ["s2493_01_characters_test.sql"])
    write_updates(root, "realmd", ["s2474_01_realmd_test.sql"])
    write_updates(root, "mangos", ["s2494_01_mangos_test.sql"])


class ExpectedVersionsTest(unittest.TestCase):
    def test_uses_the_last_update_in_each_folder(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_updates(root, "characters", ["s2492_01_characters_a.sql", "s2493_01_characters_b.sql"],)
            write_updates(root, "realmd", ["s2473_01_realmd_a.sql", "s2474_01_realmd_b.sql"])
            write_updates(root, "mangos", ["s2493_01_mangos_a.sql", "s2494_01_mangos_b.sql"])
            expected = determine_version_expectations(make_stack(root))
        self.assertEqual(expected.characters_required, "required_s2493_01_characters_b")
        self.assertEqual(expected.realmd_required, "required_s2474_01_realmd_b")
        self.assertEqual(expected.world_required, "required_s2494_01_mangos_b")

    def test_world_prefix_per_expansion(self):
        prefixes = {Expansion.CLASSIC: "Classic DB", Expansion.TBC: "TBC-DB", Expansion.WOTLK: "WoTLKDB",}
        for expansion, prefix in prefixes.items():
            with self.subTest(expansion=expansion):
                with tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    write_full_core(root)
                    expected = determine_version_expectations(make_stack(root, expansion))
                self.assertEqual(expected.world_prefix, prefix)

    def test_missing_updates_raise(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValidationError) as caught:
                determine_version_expectations(make_stack(Path(directory)))
        self.assertIn("no SQL updates", str(caught.exception))


class FakeClient:
    """Stand-in for DatabaseClient that answers canned queries."""

    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    def query(self, database, sql):
        self.calls.append((database, sql))
        for needle, rows in self.responses.items():
            if needle in sql:
                return rows
        raise AssertionError(f"unexpected query: {sql}")


class ReadVersionsTest(unittest.TestCase):
    def test_reads_columns_and_world_strings(self):
        client = FakeClient(
            {
                "TABLE_NAME = 'character_db_version'": [["required_s2493_01_characters_test"]],
                "TABLE_NAME = 'realmd_db_version'": [["required_s2474_01_realmd_test"]],
                "TABLE_NAME = 'db_version'": [["version"], ["creature_ai_version"], ["required_s2494_01_mangos_test"]],
                "COALESCE(version": [["TBC-DB v1.11", "ACID 2.4.3"]],
            }
        )
        versions = read_versions(client, make_stack(Path("/srv/core")))
        self.assertEqual(versions.world_version, "TBC-DB v1.11")
        self.assertEqual(versions.creature_ai_version, "ACID 2.4.3")
        self.assertIn("required_s2493_01_characters_test", versions.characters_columns)
        self.assertIn("required_s2474_01_realmd_test", versions.realmd_columns)
        self.assertIn("required_s2494_01_mangos_test", versions.world_columns)
        databases = [call[0] for call in client.calls]
        self.assertEqual(databases, ["characters", "realmd", "mangos", "mangos"])

    def test_missing_world_row_gives_empty_strings(self):
        client = FakeClient(
            {
                "TABLE_NAME = 'character_db_version'": [],
                "TABLE_NAME = 'realmd_db_version'": [],
                "TABLE_NAME = 'db_version'": [],
                "COALESCE(version": [],
            }
        )
        versions = read_versions(client, make_stack(Path("/srv/core")))
        self.assertEqual(versions.world_version, "")
        self.assertEqual(versions.creature_ai_version, "")
        self.assertEqual(versions.world_columns, frozenset())


def version_expectations() -> VersionExpectations:
    return VersionExpectations(
        expansion=Expansion.TBC,
        world_prefix="TBC-DB",
        characters_required="required_s2493_a",
        realmd_required="required_s2474_b",
        world_required="required_s2494_c",
    )


def schema_versions(**overrides) -> SchemaVersions:
    values = {
        "world_version": "TBC-DB v1.11",
        "creature_ai_version": "ACID 2.4.3",
        "characters_columns": frozenset({"required_s2493_a"}),
        "realmd_columns": frozenset({"required_s2474_b"}),
        "world_columns": frozenset({"required_s2494_c"}),
    }
    values.update(overrides)
    return SchemaVersions(**values)


class RequireCurrentVersionsTest(unittest.TestCase):
    def test_matching_versions_pass(self):
        require_current_versions(schema_versions(), version_expectations())

    def test_missing_column_names_the_stack(self):
        with self.assertRaises(ValidationError) as caught:
            require_current_versions(schema_versions(characters_columns=frozenset({"required_s2492_old"})), version_expectations())
        message = str(caught.exception)
        self.assertIn("tbc.characters", message)
        self.assertIn("expected required_s2493_a", message)
        self.assertIn("found required_s2492_old", message)

    def test_no_required_column_is_reported(self):
        with self.assertRaises(ValidationError) as caught:
            require_current_versions(schema_versions(world_columns=frozenset({"version", "creature_ai_version"})), version_expectations())
        self.assertIn("found no required column", str(caught.exception))

    def test_wrong_world_prefix_is_reported(self):
        with self.assertRaises(ValidationError) as caught:
            require_current_versions(schema_versions(world_version="WoTLKDB v1.9"), version_expectations())
        message = str(caught.exception)
        self.assertIn("tbc.world", message)
        self.assertIn("TBC-DB", message)
        self.assertIn("WoTLKDB v1.9", message)

    def test_ahead_schema_is_reported(self):
        columns = frozenset({"required_s2493_a", "required_s2500_newer"})
        with self.assertRaises(ValidationError) as caught:
            require_current_versions(schema_versions(characters_columns=columns), version_expectations())
        message = str(caught.exception)
        self.assertIn("tbc.characters", message)
        self.assertIn("expected required_s2493_a", message)
        self.assertIn("found required_s2500_newer", message)

    def test_multiple_required_columns_pass_when_the_newest_matches(self):
        columns = frozenset({"required_s2492_old", "required_s2493_a"})
        require_current_versions(schema_versions(characters_columns=columns), version_expectations())


if __name__ == "__main__":
    unittest.main()
