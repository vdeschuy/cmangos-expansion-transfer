from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from collections.abc import Callable, Generator, Iterable, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from .config import Config, StackConfig
from .errors import DbError


QUERY_TIMEOUT_SECONDS = 10

SCRIPT_TIMEOUT_SECONDS = 120

# CMaNGOS data is UTF-8; pin it so the host locale cannot change the dump or query text.
CLIENT_CHARACTER_SET_OPTION = "--default-character-set=utf8"

# Without --raw the batch client escapes these; unescaping keeps a tab or newline inside a value from splitting its row.
BATCH_ESCAPES = {"0": "\0", "n": "\n", "t": "\t", "\\": "\\"}

COLUMN_TYPES_QUERY = """SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE, IS_NULLABLE
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = DATABASE()
  AND TABLE_NAME IN ({table_list})"""

COLUMN_NAMES_BY_TABLE_QUERY = """SELECT TABLE_NAME, COLUMN_NAME
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = DATABASE()
  AND TABLE_NAME IN ({table_list})
ORDER BY TABLE_NAME, ORDINAL_POSITION"""

# A plan only needs to know a table exists, so this query asks for no more than the name.
TABLES_QUERY = """SELECT TABLE_NAME
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = DATABASE()
  AND TABLE_NAME IN ({table_list})"""

# A written table whose engine is not transactional cannot roll back, so apply reads the engine of the tables it writes.
TABLE_ENGINES_QUERY = """SELECT TABLE_NAME, ENGINE
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = DATABASE()
  AND TABLE_NAME IN ({table_list})"""


class DatabaseClient:
    """Run queries for one configured stack."""

    def __init__(self, stack: StackConfig, client_path: str, runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,) -> None:
        self.stack = stack
        self.client_path = client_path
        self._runner = runner
        self.defaults_path = self._write_defaults()

    def __enter__(self) -> "DatabaseClient":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        self.defaults_path.unlink(missing_ok=True)

    def query(self, database: str, sql: str) -> list[list[str]]:
        """Run one statement and return its rows split on tabs."""
        return _split_rows(self._run(database, sql, skip_column_names=True))

    def execute_script(self, database: str, script: str, timeout_seconds: int = SCRIPT_TIMEOUT_SECONDS) -> None:
        """Run one multi-statement script on stdin, for a transaction."""
        command = [*self._base_command(), database]
        self._run_command(database, command, timeout_seconds, script)

    def _write_defaults(self) -> Path:
        descriptor, temp_path = tempfile.mkstemp(prefix="cmangos-transfer-", suffix=".cnf")
        with os.fdopen(descriptor, "w", encoding="utf-8") as config_file:
            config_file.write("[client]\n")
            config_file.write(f"host={_quote_option(self.stack.host)}\n")
            config_file.write(f"port={self.stack.port}\n")
            config_file.write(f"user={_quote_option(self.stack.user)}\n")
            config_file.write(f"password={_quote_option(self.stack.password)}\n")
        return Path(temp_path)

    def _base_command(self) -> list[str]:
        """Return the batch client options shared by queries and scripts."""
        return [
            self.client_path,
            f"--defaults-extra-file={self.defaults_path}",
            "--protocol=TCP",
            "--connect-timeout=5",
            "--batch",
            CLIENT_CHARACTER_SET_OPTION,
        ]

    def _query_with_columns(self, database: str, sql: str) -> tuple[tuple[str, ...], list[list[str]]]:
        """Run one statement and return its column names and its rows."""
        output_lines = self._run(database, sql, skip_column_names=False).splitlines()
        if not output_lines:
            return (), []
        column_names = _split_row(output_lines[0])
        return tuple(column_names), [_split_row(line) for line in output_lines[1:]]

    def _run(self, database: str, sql: str, *, skip_column_names: bool) -> str:
        command = self._base_command()
        if skip_column_names:
            command.append("--skip-column-names")
        command.extend([database, "-e", sql])
        return self._run_command(database, command, QUERY_TIMEOUT_SECONDS)

    def _run_command(self, database: str, command: list[str], timeout_seconds: int, standard_input: str | None = None) -> str:
        context = f"{self.stack.expansion} {database}"
        try:
            client_run = self._runner(command, capture_output=True, text=True, encoding="utf-8", timeout=timeout_seconds, input=standard_input)
        except subprocess.TimeoutExpired as exc:
            raise DbError(f"{context}: client timed out after {timeout_seconds} seconds") from exc
        except OSError as exc:
            raise DbError(f"{context}: cannot run {self.client_path}: {exc}") from exc
        if client_run.returncode != 0:
            client_error = client_run.stderr.strip() or (f"client exited with {client_run.returncode}")
            raise DbError(f"{context}: {client_error}")
        return client_run.stdout


@dataclass(frozen=True)
class ColumnType:
    """One column's declared type and whether it allows NULL."""

    data_type: str
    is_nullable: bool


ColumnsByTable = Mapping[str, tuple[str, ...]]


@contextmanager
def open_stack_clients(config: Config) -> Generator[tuple[DatabaseClient, DatabaseClient], None, None]:
    """Yield one client per stack and close both afterwards."""
    client_path = find_mysql_client(config.mysql_client)
    with DatabaseClient(config.source, client_path) as source_client, DatabaseClient(config.target, client_path) as target_client:
        yield source_client, target_client


def find_mysql_client(configured_path: str | None) -> str:
    """Return the client to run: the configured path, else mariadb, else mysql."""
    if configured_path:
        return configured_path
    return _find_executable(("mariadb", "mysql"), "no MySQL client found: install mariadb or mysql, or set mysql_client")


def find_dump_client(configured_path: str | None) -> str:
    """Return the dump client to run: the configured path, else mariadb-dump, else mysqldump."""
    if configured_path:
        return configured_path
    return _find_executable(("mariadb-dump", "mysqldump"), "no MySQL dump client found: install mariadb-dump or mysqldump, or set mysql_dump_client")


def read_existing_tables(client: DatabaseClient, database: str, table_names: Iterable[str]) -> frozenset[str]:
    """Return the named tables that exist on this stack."""
    ordered_names = sorted(set(table_names))
    if not ordered_names:
        return frozenset()
    rows = client.query(database, TABLES_QUERY.format(table_list=_sql_literals(ordered_names)))
    return frozenset(row[0] for row in rows)


def read_table_engines(client: DatabaseClient, database: str, table_names: Iterable[str]) -> dict[str, str]:
    """Return the storage engine of the named tables, keyed by table name."""
    ordered_names = sorted(set(table_names))
    if not ordered_names:
        return {}
    return {table_name: engine or "" for table_name, engine in client.query(database, TABLE_ENGINES_QUERY.format(table_list=_sql_literals(ordered_names)))}


def read_column_types_by_table(client: DatabaseClient, database: str, table_names: Iterable[str]) -> dict[str, dict[str, ColumnType]]:
    """Return each column's declared type and nullability, per named table, in one query."""
    ordered_names = sorted(set(table_names))
    if not ordered_names:
        return {}
    cache = getattr(client, "_column_types_by_table_cache", None)
    if cache is None:
        cache = {}
        setattr(client, "_column_types_by_table_cache", cache)
    if database not in cache:
        cache[database] = _read_column_types_by_table(client, database, ordered_names)
    return cache[database]


def read_column_names_by_table(client: DatabaseClient, database: str, table_names: Iterable[str]) -> ColumnsByTable:
    """Return each named table's column names in table order, with an empty tuple for a missing table."""
    ordered_names = sorted(set(table_names))
    if not ordered_names:
        return {}
    columns_by_table: dict[str, list[str]] = {table_name: [] for table_name in ordered_names}
    rows = client.query(database, COLUMN_NAMES_BY_TABLE_QUERY.format(table_list=_sql_literals(ordered_names)))
    for table_name, column_name in rows:
        columns_by_table.setdefault(table_name, []).append(column_name)
    return {table_name: tuple(column_names) for table_name, column_names in columns_by_table.items()}


def read_table_rows(client: DatabaseClient, database: str, table_name: str, key_column: str, key_value: int) -> tuple[dict[str, str], ...]:
    """Return the rows of one table that match a numeric key, keyed by column name."""
    column_names, rows = client._query_with_columns(database, f"SELECT * FROM {table_name} WHERE {key_column} = {int(key_value)}")
    return tuple(dict(zip(column_names, row)) for row in rows)


def read_table_rows_for_ids(client: DatabaseClient, database: str, table_name: str, key_column: str, key_values: Iterable[int]) -> tuple[dict[str, str], ...]:
    """Return the rows of one table whose numeric key is in the given set."""
    ordered_keys = sorted(set(key_values))
    if not ordered_keys:
        return ()
    key_list = ", ".join(str(key_value) for key_value in ordered_keys)
    column_names, rows = client._query_with_columns(database, f"SELECT * FROM {table_name} WHERE {key_column} IN ({key_list})")
    return tuple(dict(zip(column_names, row)) for row in rows)


def sql_text_literal(text: str) -> str:
    """Return text as a UTF-8 SQL string literal that needs no escaping."""
    return f"CONVERT(X'{text.encode('utf-8').hex()}' USING utf8)"


def _sql_literals(values: Iterable[str]) -> str:
    """Return the values as a comma-separated SQL literal list."""
    return ", ".join(sql_text_literal(value) for value in values)


def _find_executable(candidates: tuple[str, ...], message: str) -> str:
    for client_name in candidates:
        executable = shutil.which(client_name)
        if executable is not None:
            return executable
    raise DbError(message)


def _split_rows(output: str) -> list[list[str]]:
    return [_split_row(line) for line in output.splitlines()]


def _split_row(line: str) -> list[str]:
    return [_unescape_batch_value(value) for value in line.split("\t")]


def _unescape_batch_value(value: str) -> str:
    result: list[str] = []
    index = 0
    while index < len(value):
        if value[index] == "\\" and index + 1 < len(value):
            escaped = BATCH_ESCAPES.get(value[index + 1])
            if escaped is not None:
                result.append(escaped)
                index += 2
                continue
        result.append(value[index])
        index += 1
    return "".join(result)


def _quote_option(raw_value: str) -> str:
    """Quote a value for a MySQL option file."""
    escaped = raw_value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _read_column_types_by_table(client: DatabaseClient, database: str, ordered_names: list[str]) -> dict[str, dict[str, ColumnType]]:
    table_list = _sql_literals(ordered_names)
    types_by_table: dict[str, dict[str, ColumnType]] = {table_name: {} for table_name in ordered_names}
    for table_name, column_name, data_type, is_nullable in client.query(database, COLUMN_TYPES_QUERY.format(table_list=table_list)):
        types_by_table.setdefault(table_name, {})[column_name] = ColumnType(data_type=data_type, is_nullable=is_nullable == "YES")
    return types_by_table
