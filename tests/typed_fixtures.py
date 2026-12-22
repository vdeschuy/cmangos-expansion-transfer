"""Column types for the fixture rows, derived from the row classes' own declarations."""

from __future__ import annotations

from dataclasses import fields
from typing import get_args, get_type_hints

from cmangos_expansion_transfer.db import ColumnType
from cmangos_expansion_transfer.plan.rows import TABLE_ROW_CLASSES


def inferred_column_types_by_table() -> dict[str, dict[str, ColumnType]]:
    """Return every declared field as a nullable column of the type it declares."""
    types_by_table: dict[str, dict[str, ColumnType]] = {}
    for row_class in TABLE_ROW_CLASSES:
        hints = get_type_hints(row_class)
        types_by_table[row_class.table_name] = {
            row_class.column_names.get(row_field.name, row_field.name): ColumnType(
                data_type="text" if row_field.name in row_class.decoders or int not in get_args(hints[row_field.name]) else "int",
                is_nullable=True,
            )
            for row_field in fields(row_class)
        }
    return types_by_table
