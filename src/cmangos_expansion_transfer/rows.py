from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from dataclasses import fields
from typing import ClassVar

from .errors import ValidationError

Value = int | float | str | None

INTEGER_TYPES = frozenset({"tinyint", "smallint", "mediumint", "int", "bigint"})
FLOAT_TYPES = frozenset({"float", "double"})
BINARY_TYPES = frozenset({"binary", "varbinary", "blob", "tinyblob", "mediumblob", "longblob", "bit"})


class TableRow(Mapping[str, Value]):
    """Every column of one row; a subclass adds typed fields for the columns its rule reads.

    `values` always holds the complete row, so a write can carry the columns no rule touches.
    It behaves as a mapping, which keeps code that still indexes by column name working while the rules move to typed fields.
    """

    table_name: ClassVar[str] = ""
    column_names: ClassVar[dict[str, str]] = {}
    # Fields whose stored text is a packed list: the decoder runs after the type conversion.
    decoders: ClassVar[dict[str, Callable[[str], object]]] = {}
    values: dict[str, Value]

    def __getitem__(self, column_name: str) -> Value:
        return self.values[column_name]

    def __iter__(self) -> Iterator[str]:
        return iter(self.values)

    def __len__(self) -> int:
        return len(self.values)

    @classmethod
    def from_values(
        cls,
        values: dict[str, Value],
        column_types: Mapping[str, str],
        nullable_columns: frozenset[str] = frozenset(),
    ) -> "TableRow":
        """Build the row, converting the typed fields it holds and keeping the whole row in `values`.

        A partial row leaves the absent typed fields at None; a real `SELECT *` always carries them.
        """
        typed_values = {}
        # A column the row does not carry leaves its field at the None default, so a partial row is legal.
        for row_field in fields(cls):
            # The field name and column name do not always match. Column name can be a reserved Python keyword, or it can be camelCase, while the fields are snake_case.
            column_name = cls.column_names.get(row_field.name, row_field.name)
            if column_name not in values:
                continue
            converted = convert_value(
                cls.table_name,
                column_name,
                values[column_name],
                column_types.get(column_name, ""),
                column_name in nullable_columns,
            )
            decoder = cls.decoders.get(row_field.name)
            if decoder is None or converted is None:
                typed_values[row_field.name] = converted
                continue
            try:
                typed_values[row_field.name] = decoder(converted)
            except (TypeError, ValueError) as exc:
                raise ValidationError(f"{cls.table_name}.{column_name}: {converted!r} is not a valid packed list") from exc
        row = cls(**typed_values)
        # The row is frozen, so the complete stored row is attached past the generated setter.
        object.__setattr__(row, "values", dict(values))
        return row


def convert_value(table_name: str, column_name: str, raw_value: Value, data_type: str, nullable: bool) -> Value:
    """Convert one stored value to the type its column declares."""
    if raw_value is None:
        return None
    if not isinstance(raw_value, str):
        return raw_value
    if raw_value == "NULL" and nullable:
        return None
    if data_type in BINARY_TYPES:
        raise ValidationError(f"{table_name}.{column_name}: binary columns are not supported; no planned table has one")
    if data_type in INTEGER_TYPES:
        return _convert(raw_value, int, table_name, column_name, data_type)
    if data_type in FLOAT_TYPES:
        return _convert(raw_value, float, table_name, column_name, data_type)
    return raw_value


def _convert(raw_value: str, converter: type, table_name: str, column_name: str, data_type: str) -> Value:
    try:
        return converter(raw_value)
    except ValueError as exc:
        raise ValidationError(f"{table_name}.{column_name}: {raw_value!r} is not a valid {data_type}") from exc
