from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

from .errors import DbcError
from .expansion import Expansion

# A DBC file starts with the four-byte "WDBC" magic, then four little-endian uint32 values: record count, field count, record size and string block size.
HEADER_SIZE = 20
MAGIC = b"WDBC"

# Every expansion ships these nine files; TBC and WotLK add CharTitles, and WotLK adds Achievement.
_SHARED_DBC_FILES = frozenset({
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

REQUIRED_DBC_FILES = {
    Expansion.CLASSIC: _SHARED_DBC_FILES,
    Expansion.TBC: _SHARED_DBC_FILES | {"CharTitles.dbc"},
    Expansion.WOTLK: _SHARED_DBC_FILES | {"CharTitles.dbc", "Achievement.dbc"},
}

# The field that holds the name, verified against the live client data. The layout moves between client versions, so each expansion names its own index.
NAME_FIELD_INDEXES = {
    Expansion.CLASSIC: {
        "Spell.dbc": 120,
        "Faction.dbc": 19,
        "TaxiNodes.dbc": 5,
        "SkillLine.dbc": 3,
        "ItemRandomProperties.dbc": 1,
    },
    Expansion.TBC: {
        "Spell.dbc": 127,
        "Faction.dbc": 19,
        "TaxiNodes.dbc": 5,
        "CharTitles.dbc": 2,
        "SkillLine.dbc": 3,
        "ItemRandomProperties.dbc": 1,
    },
    Expansion.WOTLK: {
        "Spell.dbc": 136,
        "Faction.dbc": 23,
        "TaxiNodes.dbc": 5,
        "CharTitles.dbc": 2,
        "SkillLine.dbc": 3,
        "ItemRandomProperties.dbc": 1,
    },
}

# Talent.dbc holds the spell of each talent rank in fields 4 to 12.
TALENT_SPELL_FIELDS = range(4, 13)


@dataclass(frozen=True)
class DbcSentinel:
    """A record ID that only some expansions ship."""

    dbc_file_name: str
    record_id: int
    record_label: str
    expansions_with_id: frozenset[Expansion]


# A DBC set identifies its expansion by the races and classes it contains: blood elf (10) and draenei (11) arrive with TBC, death knight (6) with WotLK.
_DBC_SENTINELS = (
    DbcSentinel(
        dbc_file_name="ChrRaces.dbc",
        record_id=10,
        record_label="race 10 (blood elf)",
        expansions_with_id=frozenset({Expansion.TBC, Expansion.WOTLK}),
    ),
    DbcSentinel(
        dbc_file_name="ChrRaces.dbc",
        record_id=11,
        record_label="race 11 (draenei)",
        expansions_with_id=frozenset({Expansion.TBC, Expansion.WOTLK}),
    ),
    DbcSentinel(
        dbc_file_name="ChrClasses.dbc",
        record_id=6,
        record_label="class 6 (death knight)",
        expansions_with_id=frozenset({Expansion.WOTLK}),
    ),
)


@dataclass(frozen=True)
class DbcHeader:
    """The header values of one DBC file."""

    dbc_file_path: Path
    record_count: int
    field_count: int
    record_size: int
    string_block_size: int


def require_dbc_set(dbc_directory: Path, expansion: Expansion) -> list[DbcHeader]:
    """Read every DBC file an expansion requires, raising DbcError on the first missing or malformed one."""
    if not dbc_directory.is_dir():
        raise DbcError(f"{dbc_directory}: DBC directory not found")

    dbc_headers: list[DbcHeader] = []
    for dbc_file_name in required_dbc_files(expansion):
        dbc_file_path = dbc_directory / dbc_file_name
        if not dbc_file_path.is_file():
            raise DbcError(f"{dbc_file_path}: missing required DBC file")
        dbc_headers.append(read_dbc_header(dbc_file_path))

    record_ids_by_file: dict[Path, set[int]] = {}
    for dbc_sentinel in _DBC_SENTINELS:
        dbc_sentinel_file_path = dbc_directory / dbc_sentinel.dbc_file_name
        if dbc_sentinel_file_path not in record_ids_by_file:
            record_ids_by_file[dbc_sentinel_file_path] = read_record_ids(dbc_sentinel_file_path)
        sentinel_present = dbc_sentinel.record_id in record_ids_by_file[dbc_sentinel_file_path]
        if expansion in dbc_sentinel.expansions_with_id and not sentinel_present:
            raise DbcError(f"{dbc_sentinel_file_path}: {expansion} DBC set is missing {dbc_sentinel.record_label}")
        if expansion not in dbc_sentinel.expansions_with_id and sentinel_present:
            raise DbcError(f"{dbc_sentinel_file_path}: {expansion} DBC set must not contain {dbc_sentinel.record_label}")

    return dbc_headers


def required_dbc_files(expansion: Expansion) -> tuple[str, ...]:
    """Return the DBC file names an expansion requires, sorted."""
    return tuple(sorted(REQUIRED_DBC_FILES[expansion]))


def read_record_ids(dbc_file_path: Path) -> set[int]:
    """Return the first field of every record in one DBC file."""
    header = read_dbc_header(dbc_file_path)
    try:
        file_bytes = dbc_file_path.read_bytes()
    except OSError as exc:
        raise DbcError(f"{dbc_file_path}: {exc.strerror or exc}") from exc
    return {struct.unpack_from("<I", file_bytes, HEADER_SIZE + index * header.record_size)[0] for index in range(header.record_count)}


def read_talent_spell_ids(dbc_file_path: Path) -> frozenset[int]:
    """Return every spell a talent grants, across all its ranks."""
    header = read_dbc_header(dbc_file_path)
    if header.field_count <= max(TALENT_SPELL_FIELDS):
        raise DbcError(f"{dbc_file_path}: {header.field_count} fields, expected at least {max(TALENT_SPELL_FIELDS) + 1}")
    try:
        file_bytes = dbc_file_path.read_bytes()
    except OSError as exc:
        raise DbcError(f"{dbc_file_path}: {exc.strerror or exc}") from exc
    spell_ids: set[int] = set()
    for index in range(header.record_count):
        record_start = HEADER_SIZE + index * header.record_size
        for field_index in TALENT_SPELL_FIELDS:
            spell_id = struct.unpack_from("<I", file_bytes, record_start + field_index * 4)[0]
            if spell_id:
                spell_ids.add(spell_id)
    return frozenset(spell_ids)


def read_record_names(dbc_file_path: Path, name_field_index: int) -> dict[int, str]:
    """Return the name field of every record in one DBC file."""
    header = read_dbc_header(dbc_file_path)
    if not 0 <= name_field_index < header.field_count:
        raise DbcError(f"{dbc_file_path}: no field {name_field_index}, {header.field_count} fields")
    try:
        file_bytes = dbc_file_path.read_bytes()
    except OSError as exc:
        raise DbcError(f"{dbc_file_path}: {exc.strerror or exc}") from exc

    string_block_start = HEADER_SIZE + header.record_count * header.record_size
    string_block = file_bytes[string_block_start:string_block_start + header.string_block_size]
    names: dict[int, str] = {}
    for index in range(header.record_count):
        record_start = HEADER_SIZE + index * header.record_size
        record_id = struct.unpack_from("<I", file_bytes, record_start)[0]
        string_offset = struct.unpack_from("<I", file_bytes, record_start + name_field_index * 4)[0]
        if string_offset == 0 or string_offset >= len(string_block):
            continue
        string_end = string_block.find(b"\0", string_offset)
        if string_end < 0:
            continue
        names[record_id] = string_block[string_offset:string_end].decode("utf-8", errors="replace")
    return names


def read_dbc_header(dbc_file_path: Path) -> DbcHeader:
    """Read and check one DBC header, raising DbcError on the first problem."""
    try:
        with dbc_file_path.open("rb") as file_handle:
            header_bytes = file_handle.read(HEADER_SIZE)
        file_size = dbc_file_path.stat().st_size
    except OSError as exc:
        raise DbcError(f"{dbc_file_path}: {exc.strerror or exc}") from exc

    if len(header_bytes) < HEADER_SIZE:
        raise DbcError(f"{dbc_file_path}: truncated header, expected {HEADER_SIZE} bytes, found {len(header_bytes)}")

    magic, record_count, field_count, record_size, string_block_size = struct.unpack("<4sIIII", header_bytes)
    if magic != MAGIC:
        raise DbcError(f"{dbc_file_path}: expected {MAGIC.decode()!r} magic, found {magic!r}")

    expected_record_size = field_count * 4
    if record_size != expected_record_size:
        raise DbcError(f"{dbc_file_path}: record size {record_size} does not match {field_count} fields of 4 bytes")

    expected_size = HEADER_SIZE + record_count * record_size + string_block_size
    if expected_size > file_size:
        raise DbcError(f"{dbc_file_path}: expected {expected_size} bytes, found {file_size}")

    return DbcHeader(
        dbc_file_path=dbc_file_path,
        record_count=record_count,
        field_count=field_count,
        record_size=record_size,
        string_block_size=string_block_size
    )
