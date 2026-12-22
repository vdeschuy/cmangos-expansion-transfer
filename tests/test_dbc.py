"""Tests for reading DBC files."""

import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from cmangos_expansion_transfer.expansion import Expansion
from cmangos_expansion_transfer.dbc import DbcHeader, NAME_FIELD_INDEXES, REQUIRED_DBC_FILES, read_dbc_header, read_record_ids, read_record_names, read_talent_spell_ids, require_dbc_set, required_dbc_files
from cmangos_expansion_transfer.errors import DbcError

BASE_DBC_FILES = frozenset({
    "Spell.dbc",
    "Talent.dbc",
    "SpellItemEnchantment.dbc",
    "Faction.dbc",
    "TaxiNodes.dbc",
    "ChrRaces.dbc",
    "ChrClasses.dbc",
    "SkillLine.dbc",
    "ItemRandomProperties.dbc",
})

# The race and class IDs each expansion ships, copied from the real DBC files so the fixtures pass the sentinel checks.
CLASSIC_RACE_IDS = frozenset({1, 2, 3, 4, 5, 6, 7, 8, 9})
EXPANSION_RACE_IDS = {
    Expansion.CLASSIC: CLASSIC_RACE_IDS,
    Expansion.TBC: CLASSIC_RACE_IDS | {10, 11},
    Expansion.WOTLK: CLASSIC_RACE_IDS | {10, 11},
}
CLASSIC_CLASS_IDS = frozenset({1, 2, 3, 4, 5, 7, 8, 9, 11})
EXPANSION_CLASS_IDS = {
    Expansion.CLASSIC: CLASSIC_CLASS_IDS,
    Expansion.TBC: CLASSIC_CLASS_IDS,
    Expansion.WOTLK: CLASSIC_CLASS_IDS | {6},
}


def write_dbc(
    dbc_file_path: Path,
    *,
    magic: bytes = b"WDBC",
    record_count: int = 1,
    field_count: int = 2,
    record_size: int | None = None,
    string_block_size: int = 0,
    body: bytes | None = None,
) -> None:
    if record_size is None:
        record_size = field_count * 4
    if body is None:
        body = b"\0" * (record_count * record_size + string_block_size)
    dbc_file_path.write_bytes(magic + struct.pack("<IIII", record_count, field_count, record_size, string_block_size) + body)


def write_records(dbc_file_path: Path, records: list[tuple[int, ...]]) -> None:
    field_count = len(records[0]) if records else 1
    body = b"".join(struct.pack(f"<{field_count}I", *record) for record in records)
    write_dbc(dbc_file_path, record_count=len(records), field_count=field_count, body=body)


def write_named_records(dbc_file_path: Path, records: list[tuple[int, str]], name_field_index: int = 1) -> None:
    field_count = name_field_index + 1
    string_block = b"\0"
    packed_records = []
    for record_id, name in records:
        record_fields = [0] * field_count
        record_fields[0] = record_id
        record_fields[name_field_index] = len(string_block)
        packed_records.append(struct.pack(f"<{field_count}I", *record_fields))
        string_block += name.encode("utf-8") + b"\0"
    write_dbc(dbc_file_path, record_count=len(records), field_count=field_count, string_block_size=len(string_block), body=b"".join(packed_records) + string_block)


def write_dbc_set(dbc_directory: Path, expansion: Expansion, *, skip: str | None = None) -> None:
    dbc_directory.mkdir(parents=True, exist_ok=True)
    for dbc_file_name in required_dbc_files(expansion):
        if dbc_file_name == skip:
            continue
        dbc_file_path = dbc_directory / dbc_file_name
        if dbc_file_name == "ChrRaces.dbc":
            write_records(dbc_file_path, [(race_id, 0) for race_id in sorted(EXPANSION_RACE_IDS[expansion])])
        elif dbc_file_name == "ChrClasses.dbc":
            write_records(dbc_file_path, [(class_id, 0) for class_id in sorted(EXPANSION_CLASS_IDS[expansion])])
        else:
            write_dbc(dbc_file_path)


class RequiredDbcFilesTest(unittest.TestCase):
    def test_covers_every_expansion(self):
        self.assertEqual(set(REQUIRED_DBC_FILES), set(Expansion))

    def test_every_expansion_requires_the_shared_files(self):
        for expansion in Expansion:
            with self.subTest(expansion=expansion):
                self.assertLessEqual(BASE_DBC_FILES, REQUIRED_DBC_FILES[expansion])

    def test_classic_adds_no_expansion_specific_files(self):
        required_files = required_dbc_files(Expansion.CLASSIC)
        self.assertNotIn("CharTitles.dbc", required_files)
        self.assertNotIn("Achievement.dbc", required_files)

    def test_tbc_adds_char_titles_only(self):
        required_files = required_dbc_files(Expansion.TBC)
        self.assertIn("CharTitles.dbc", required_files)
        self.assertNotIn("Achievement.dbc", required_files)

    def test_wotlk_adds_char_titles_and_achievement(self):
        required_files = required_dbc_files(Expansion.WOTLK)
        self.assertIn("CharTitles.dbc", required_files)
        self.assertIn("Achievement.dbc", required_files)

    def test_required_files_are_sorted(self):
        for expansion in Expansion:
            with self.subTest(expansion=expansion):
                required_files = required_dbc_files(expansion)
                self.assertEqual(list(required_files), sorted(required_files))


class ReadDbcHeaderTest(unittest.TestCase):
    def test_valid_header_returns_counts(self):
        with tempfile.TemporaryDirectory() as directory:
            dbc_file_path = Path(directory) / "Spell.dbc"
            write_dbc(dbc_file_path, record_count=3, field_count=5, string_block_size=7)
            header = read_dbc_header(dbc_file_path)
        self.assertEqual(header, DbcHeader(dbc_file_path=dbc_file_path, record_count=3, field_count=5, record_size=20, string_block_size=7))

    def test_wrong_magic_names_the_expected_magic(self):
        with tempfile.TemporaryDirectory() as directory:
            dbc_file_path = Path(directory) / "Spell.dbc"
            write_dbc(dbc_file_path, magic=b"XXXX")
            with self.assertRaises(DbcError) as caught:
                read_dbc_header(dbc_file_path)
        self.assertIn("WDBC", str(caught.exception))

    def test_truncated_header_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            dbc_file_path = Path(directory) / "Spell.dbc"
            dbc_file_path.write_bytes(b"WDBC")
            with self.assertRaises(DbcError) as caught:
                read_dbc_header(dbc_file_path)
        self.assertIn("truncated header", str(caught.exception))

    def test_record_size_must_match_the_field_count(self):
        with tempfile.TemporaryDirectory() as directory:
            dbc_file_path = Path(directory) / "Spell.dbc"
            write_dbc(dbc_file_path, field_count=2, record_size=12)
            with self.assertRaises(DbcError) as caught:
                read_dbc_header(dbc_file_path)
        self.assertIn("record size 12", str(caught.exception))

    def test_file_must_hold_every_record_and_the_string_block(self):
        with tempfile.TemporaryDirectory() as directory:
            dbc_file_path = Path(directory) / "Spell.dbc"
            write_dbc(dbc_file_path, record_count=2, field_count=2, string_block_size=4, body=b"\0" * 4)
            with self.assertRaises(DbcError) as caught:
                read_dbc_header(dbc_file_path)
        message = str(caught.exception)
        self.assertIn("expected 40 bytes", message)
        self.assertIn("found 24", message)

    def test_missing_file_names_the_path(self):
        with tempfile.TemporaryDirectory() as directory:
            dbc_file_path = Path(directory) / "Missing.dbc"
            with self.assertRaises(DbcError) as caught:
                read_dbc_header(dbc_file_path)
        self.assertIn("Missing.dbc", str(caught.exception))


class ReadRecordIdsTest(unittest.TestCase):
    def test_returns_the_first_field_of_every_record(self):
        with tempfile.TemporaryDirectory() as directory:
            dbc_file_path = Path(directory) / "ChrRaces.dbc"
            write_records(dbc_file_path, [(1, 99), (2, 88)])
            record_ids = read_record_ids(dbc_file_path)
        self.assertEqual(record_ids, {1, 2})

    def test_empty_file_returns_no_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            dbc_file_path = Path(directory) / "ChrRaces.dbc"
            write_records(dbc_file_path, [])
            record_ids = read_record_ids(dbc_file_path)
        self.assertEqual(record_ids, set())

    def test_duplicate_ids_collapse(self):
        with tempfile.TemporaryDirectory() as directory:
            dbc_file_path = Path(directory) / "ChrRaces.dbc"
            write_records(dbc_file_path, [(1, 99), (1, 88)])
            record_ids = read_record_ids(dbc_file_path)
        self.assertEqual(record_ids, {1})

    def test_malformed_header_is_rejected_first(self):
        with tempfile.TemporaryDirectory() as directory:
            dbc_file_path = Path(directory) / "ChrRaces.dbc"
            write_dbc(dbc_file_path, magic=b"XXXX")
            with self.assertRaises(DbcError):
                read_record_ids(dbc_file_path)

    def test_unreadable_file_is_reported_as_a_dbc_error(self):
        with tempfile.TemporaryDirectory() as directory:
            dbc_file_path = Path(directory) / "ChrRaces.dbc"
            write_records(dbc_file_path, [(1, 0)])
            with mock.patch.object(Path, "read_bytes", side_effect=PermissionError(13, "Permission denied")):
                with self.assertRaises(DbcError) as caught:
                    read_record_ids(dbc_file_path)
        message = str(caught.exception)
        self.assertIn("ChrRaces.dbc", message)
        self.assertIn("Permission denied", message)


class ReadRecordNamesTest(unittest.TestCase):
    def test_returns_the_name_of_every_record(self):
        with tempfile.TemporaryDirectory() as directory:
            dbc_file_path = Path(directory) / "Spell.dbc"
            write_named_records(dbc_file_path, [(1752, "Sinister Strike"), (133, "Fireball")])
            names = read_record_names(dbc_file_path, 1)
        self.assertEqual(names, {1752: "Sinister Strike", 133: "Fireball"})

    def test_decodes_non_ascii_names(self):
        with tempfile.TemporaryDirectory() as directory:
            dbc_file_path = Path(directory) / "Spell.dbc"
            write_named_records(dbc_file_path, [(1, "Épée")])
            names = read_record_names(dbc_file_path, 1)
        self.assertEqual(names, {1: "Épée"})

    def test_field_index_must_exist(self):
        with tempfile.TemporaryDirectory() as directory:
            dbc_file_path = Path(directory) / "Spell.dbc"
            write_named_records(dbc_file_path, [(1, "Name")])
            with self.assertRaises(DbcError) as caught:
                read_record_names(dbc_file_path, 2)
        message = str(caught.exception)
        self.assertIn("no field 2", message)
        self.assertIn("2 fields", message)

    def test_missing_name_offset_is_skipped(self):
        with tempfile.TemporaryDirectory() as directory:
            dbc_file_path = Path(directory) / "Spell.dbc"
            body = struct.pack("<II", 7, 0) + b"\0"
            write_dbc(dbc_file_path, record_count=1, field_count=2, string_block_size=1, body=body)
            names = read_record_names(dbc_file_path, 1)
        self.assertEqual(names, {})


class NameFieldIndexesTest(unittest.TestCase):
    def test_covers_every_expansion(self):
        self.assertEqual(set(NAME_FIELD_INDEXES), set(Expansion))

    def test_every_indexed_file_is_required(self):
        for expansion, indexes in NAME_FIELD_INDEXES.items():
            with self.subTest(expansion=expansion):
                self.assertLessEqual(set(indexes), set(REQUIRED_DBC_FILES[expansion]))

    def test_classic_has_no_char_titles(self):
        self.assertNotIn("CharTitles.dbc", NAME_FIELD_INDEXES[Expansion.CLASSIC])

    def test_every_index_is_beyond_the_id_field(self):
        for expansion, indexes in NAME_FIELD_INDEXES.items():
            for dbc_file_name, field_index in indexes.items():
                with self.subTest(expansion=expansion, dbc_file_name=dbc_file_name):
                    self.assertGreater(field_index, 0)


class RequireDbcSetTest(unittest.TestCase):
    def test_reads_every_required_file_for_each_expansion(self):
        for expansion in Expansion:
            with self.subTest(expansion=expansion), tempfile.TemporaryDirectory() as directory:
                dbc_directory = Path(directory) / expansion
                write_dbc_set(dbc_directory, expansion)
                dbc_headers = require_dbc_set(dbc_directory, expansion)
                self.assertEqual([header.dbc_file_path.name for header in dbc_headers], list(required_dbc_files(expansion)))

    def test_extra_files_are_ignored(self):
        with tempfile.TemporaryDirectory() as directory:
            dbc_directory = Path(directory) / Expansion.CLASSIC
            write_dbc_set(dbc_directory, Expansion.CLASSIC)
            write_dbc(dbc_directory / "Extra.dbc")
            dbc_headers = require_dbc_set(dbc_directory, Expansion.CLASSIC)
        self.assertEqual(len(dbc_headers), len(required_dbc_files(Expansion.CLASSIC)))

    def test_missing_directory_names_it(self):
        with tempfile.TemporaryDirectory() as directory:
            dbc_directory = Path(directory) / "missing"
            with self.assertRaises(DbcError) as caught:
                require_dbc_set(dbc_directory, Expansion.TBC)
        self.assertIn(str(dbc_directory), str(caught.exception))

    def test_missing_file_names_it(self):
        with tempfile.TemporaryDirectory() as directory:
            dbc_directory = Path(directory) / Expansion.TBC
            write_dbc_set(dbc_directory, Expansion.TBC, skip="CharTitles.dbc")
            with self.assertRaises(DbcError) as caught:
                require_dbc_set(dbc_directory, Expansion.TBC)
        self.assertIn("CharTitles.dbc", str(caught.exception))

    def test_malformed_file_names_it(self):
        with tempfile.TemporaryDirectory() as directory:
            dbc_directory = Path(directory) / Expansion.CLASSIC
            write_dbc_set(dbc_directory, Expansion.CLASSIC)
            write_dbc(dbc_directory / "Spell.dbc", magic=b"XXXX")
            with self.assertRaises(DbcError) as caught:
                require_dbc_set(dbc_directory, Expansion.CLASSIC)
        message = str(caught.exception)
        self.assertIn("Spell.dbc", message)
        self.assertIn("WDBC", message)


class DbcSentinelTest(unittest.TestCase):
    def test_wrong_sentinel_is_rejected(self):
        cases = (
            (Expansion.CLASSIC, "ChrRaces.dbc", 10, True, "race 10"),
            (Expansion.TBC, "ChrRaces.dbc", 11, False, "race 11"),
            (Expansion.TBC, "ChrClasses.dbc", 6, True, "class 6"),
            (Expansion.WOTLK, "ChrClasses.dbc", 6, False, "class 6"),
        )
        for expansion, dbc_file_name, record_id, id_present, record_label in cases:
            with self.subTest(expansion=expansion, dbc_file_name=dbc_file_name, record_id=record_id), tempfile.TemporaryDirectory() as directory:
                dbc_directory = Path(directory) / expansion
                write_dbc_set(dbc_directory, expansion)
                dbc_file_path = dbc_directory / dbc_file_name
                record_ids = read_record_ids(dbc_file_path)
                if id_present:
                    record_ids.add(record_id)
                else:
                    record_ids.discard(record_id)
                write_records(dbc_file_path, [(sentinel_id, 0) for sentinel_id in sorted(record_ids)])

                with self.assertRaises(DbcError) as caught:
                    require_dbc_set(dbc_directory, expansion)

                message = str(caught.exception)
                self.assertIn(dbc_file_name, message)
                self.assertIn(record_label, message)
                self.assertIn(expansion, message)


class ReadTalentSpellIdsTest(unittest.TestCase):
    def test_every_rank_spell_is_collected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "Talent.dbc"
            record = (26, 41, 0, 1, 11069, 12338, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
            write_records(path, [record])
            self.assertEqual(read_talent_spell_ids(path), frozenset({11069, 12338}))

    def test_a_file_without_the_spell_fields_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "Talent.dbc"
            write_records(path, [(1, 2, 3)])
            with self.assertRaises(DbcError) as caught:
                read_talent_spell_ids(path)
            self.assertIn("expected at least 13", str(caught.exception))
