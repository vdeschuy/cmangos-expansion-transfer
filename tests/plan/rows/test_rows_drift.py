"""Opt-in check that every typed row field is a real column in the live schemas."""

import os
import unittest
from dataclasses import fields
from pathlib import Path

from cmangos_expansion_transfer.config import load_config
from cmangos_expansion_transfer.db import open_stack_clients, read_column_types_by_table
from cmangos_expansion_transfer.plan.rows import ROW_CLASS_BY_TABLE


@unittest.skipUnless(os.environ.get("CMANGOS_LIVE") == "1", "needs the live character databases")
class RowDriftTest(unittest.TestCase):
    def test_every_typed_field_is_a_column_in_the_schemas(self):
        config = load_config(Path("config.toml"))
        with open_stack_clients(config) as (source_client, target_client):
            source_types = read_column_types_by_table(source_client, config.source.characters_db, ROW_CLASS_BY_TABLE)
            target_types = read_column_types_by_table(target_client, config.target.characters_db, ROW_CLASS_BY_TABLE)
        for table_name, row_class in ROW_CLASS_BY_TABLE.items():
            for row_field in fields(row_class):
                column_name = row_class.column_names.get(row_field.name, row_field.name)
                self.assertIn(column_name, source_types[table_name], f"{row_class.__name__}.{row_field.name}")
                if target_types.get(table_name):
                    self.assertIn(column_name, target_types[table_name], f"{row_class.__name__}.{row_field.name} in the target")


if __name__ == "__main__":
    unittest.main()
