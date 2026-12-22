"""Shared fixtures for the content tests."""

"""Tests for the reference index."""

import tempfile


from pathlib import Path

from cmangos_expansion_transfer.plan.content import (
    DBC_FILES_BY_CATEGORY,
    merge_catalogs,
    read_dbc_catalog,
    read_world_catalog,
)

from cmangos_expansion_transfer.dbc import NAME_FIELD_INDEXES
from cmangos_expansion_transfer.expansion import Expansion

from tests import make_catalog

from tests.test_dbc import write_dbc_set, write_named_records

SAMPLE_RECORDS = {
    "spell": (1752, "Sinister Strike"),
    "faction": (72, "Stormwind"),
    "taxinode": (2, "Stormwind, Elwynn"),
    "title": (1, "Private %s"),
    "skill": (43, "Swords"),
    "random_property": (1179, "of the Bear"),
}

def write_reference_set(dbc_directory: Path, expansion: Expansion) -> None:
    write_dbc_set(dbc_directory, expansion)
    for category, (record_id, name) in SAMPLE_RECORDS.items():
        dbc_file_name = DBC_FILES_BY_CATEGORY[category]
        dbc_file_path = dbc_directory / dbc_file_name
        if dbc_file_path.is_file():
            write_named_records(dbc_file_path, [(record_id, name)], NAME_FIELD_INDEXES[expansion][dbc_file_name])
