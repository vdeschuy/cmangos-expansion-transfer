# Technical analysis: Configure source and target

## Summary

This story adds the first code to the repository: a Python 3.11 package, `cmangos_expansion_transfer`, with a `validate` CLI subcommand. It loads a TOML config, validates the source and target expansions, checks both MySQL-compatible stacks (MariaDB or MySQL) and their schema-version tables, checks the required DBC files, and prints a summary or a specific error. No character data is read and no database is written. The implementation uses only the standard library plus the MySQL or MariaDB client already required by CMaNGOS; the client path is optional per section, and an empty value auto-detects `mariadb` then `mysql`.

## Current implementation

There is no implementation to preserve or migrate; every file described under Proposed changes is new.

## Proposed changes

### Package and CLI

- `pyproject.toml` — project metadata, `requires-python = ">=3.11"`, no runtime dependencies, setuptools build backend, console script `cmangos-expansion-transfer = "cmangos_expansion_transfer.cli:main"`.
- `src/cmangos_expansion_transfer/__init__.py` — package marker and version string.
- `src/cmangos_expansion_transfer/__main__.py` — supports `python -m cmangos_expansion_transfer`.
- `src/cmangos_expansion_transfer/errors.py` — `TransferError` base and `ConfigError`, `ValidationError`, `DbError`, `DbcError`.
- `src/cmangos_expansion_transfer/cli.py` — `main(argv: list[str] | None = None) -> int`; a `validate` subcommand; required `--config`; prints the summary to stdout and errors to stderr; maps known errors to exit codes 2 (config/usage) and 3 (validation), with 1 for unexpected errors.
- `tests/test_cli.py` — parser and exit-code tests that inject a fake validation function, so no database is needed.
- `check.sh` — runs `compileall` and the stdlib unittest suite.

### Configuration model

- `src/cmangos_expansion_transfer/config.py` — `StackConfig`, `Config`, `load_config(path: Path) -> Config`, `parse_config(data: dict, source: Path) -> Config`; raises `ConfigError` from `errors.py`.
- `StackConfig` fields: `expansion: str`, `host: str`, `port: int`, `user: str`, `password: str`, `characters_db: str`, `world_db: str`, `realmd_db: str`, `core_path: Path`, `dbc_path: Path`.
- `parse_config` reads `[source]`, `[target]` and the optional top-level `mysql_client` and `mysql_dump_client`, rejects unknown sections and keys, requires every stack field, allows an empty password, checks that `port` is between 1 and 65535, and checks that `expansion` is one of `classic`, `tbc` or `wotlk`.
- `load_config` uses `tomllib`, wraps parse errors in `ConfigError` with the file path, and expands `~` in `core_path` and `dbc_path`.
- `config.example.toml` — committed example with `[source]` and `[target]`, the database values from `mangosd.conf.dist`, empty `core_path` and `dbc_path`, and comments mapping each key to `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USERNAME`, `MYSQL_PASSWORD`, `CHAR_DB_NAME`, `WORLD_DB_NAME`, `REALM_DB_NAME`, `CORE_PATH` and the DBC path; the top-level `mysql_client` maps to `MYSQL_PATH`.
- `.gitignore` — ignores the private `config.toml` and local variants such as `*.local.toml`.
- `tests/test_config.py` — valid config, missing section or key, wrong type, unknown key, invalid port, empty required value, the optional top-level clients and `~` expansion.

The TBC source / Classic target pair check belongs to the validation layer, not the config parser.

### Database client layer

- `src/cmangos_expansion_transfer/db.py` — `find_mysql_client`, `find_dump_client`, `DatabaseClient`, and the `DbError` path.
- `find_mysql_client` uses the configured path when set; otherwise `shutil.which("mariadb")` then `shutil.which("mysql")`; it raises `DbError` when neither is executable. `find_dump_client` does the same for `mariadb-dump` and `mysqldump`.
- `DatabaseClient(stack: StackConfig, client: str)` creates one private temporary defaults file with `[client]`, `host`, `port`, `user` and `password`, mode 0600, and removes it on exit. The password never appears in argv.
- `query(database: str, sql: str) -> list[list[str]]` runs `client --defaults-extra-file=... --protocol=TCP --connect-timeout=5 --batch --raw --skip-column-names <database> -e <sql>` through `subprocess.run(..., timeout=10)`, splits the tab-separated rows, and raises `DbError` with the stack, database and client stderr on a non-zero exit.
- `tests/test_db.py` — explicit, mariadb and mysql selection for both programs, the no-client failures, argument construction, tab splitting, non-zero exit, timeout and temp-file cleanup, using a fake subprocess runner; no database required.

### Schema version validation

- `src/cmangos_expansion_transfer/schema.py` — `SchemaVersions`, `VersionExpectations`, `expected_versions(stack: StackConfig) -> VersionExpectations`, `read_versions(client: DatabaseClient, stack: StackConfig) -> SchemaVersions`, `require_current_versions(versions, expected) -> None`.
- `expected_versions` reads the admin's core tree: the last `*.sql` in `sql/updates/characters`, `sql/updates/realmd` and `sql/updates/mangos`, then derives the expected `required_<stem>` column. It also sets the world version prefix from the expansion (`Classic DB`, `TBC-DB` or `WoTLKDB`).
- `read_versions` queries `db_version`, `character_db_version` and `realmd_db_version`: the world `version` string, `creature_ai_version`, and the `required_*` column of each table.
- `require_current_versions` raises `ValidationError` when the world version prefix is wrong or a required column is missing or differs from the core tree; the message names the stack, the expected value and the found value.
- `tests/test_schema.py` — fake core update directories and canned query rows cover valid, behind, ahead, missing directory, multiple required columns and wrong expansion prefix.

This makes the configured core revision the source of truth: the tool does not pin content versions in its own code, and it reports the versions it actually finds.

### DBC validation

- `src/cmangos_expansion_transfer/dbc.py` — `DbcHeader`, `REQUIRED_DBC_FILES`, `required_dbc_files(expansion)`, `read_dbc_header(dbc_file_path) -> DbcHeader`, `read_record_ids(dbc_file_path) -> set[int]`, `require_dbc_set(dbc_directory: Path, expansion: str) -> list[DbcHeader]`.
- `REQUIRED_DBC_FILES` requires `Spell.dbc`, `Talent.dbc`, `SpellItemEnchantment.dbc`, `Faction.dbc`, `TaxiNodes.dbc`, `ChrRaces.dbc` and `ChrClasses.dbc` for every expansion; `CharTitles.dbc` additionally for TBC and WotLK, and `Achievement.dbc` for WotLK.
- `read_dbc_header` checks the `WDBC` magic, the 20-byte minimum, `record_size == field_count * 4`, and that the header plus records plus string block fit in the file; errors name the file.
- `read_record_ids` returns the first field of each record; `require_dbc_set` uses `ChrRaces.dbc` and `ChrClasses.dbc` to catch a stack pointed at the wrong expansion: Classic must not contain races 10 or 11, TBC and WotLK must; TBC must not contain class 6, WotLK must.
- `tests/test_dbc.py` — tiny synthetic DBC files for a valid set, wrong magic, truncated header, wrong record size, missing file, wrong race/class sentinel and missing directory; no live DBC data.

### Validation orchestration

- `src/cmangos_expansion_transfer/validate.py` — `StackReport`, `ValidationReport`, `validate(config: Config) -> ValidationReport`, `require_supported_transfer(config: Config) -> None`, `require_distinct_characters(config: Config) -> None`.
- `require_supported_transfer` rejects any pair not in `SUPPORTED_PAIRS`, which holds only `("tbc", "classic")` for this story; `require_distinct_characters` rejects source and target pointing at the same characters database.
- `validate` resolves each stack's client, reads and checks its schema versions, validates its DBC set, and returns a report with the expansion, world version, ACID version, required columns and DBC file count. It uses context-managed clients and never reads character rows or writes.
- `tests/test_validate.py` — valid pair, wrong pair, identical stacks, DB/schema/DBC error propagation and report contents, with fake clients and validators; no database or DBC data.

## Data and interfaces

### Config file

`config.example.toml` has exactly two tables, `[source]` and `[target]`. Each table uses these keys:

| Key | Type | Required | Notes |
| --- | --- | --- | --- |
| `expansion` | string | yes | One of `classic`, `tbc`, `wotlk`; this story requires `tbc` for source and `classic` for target. |
| `host` | string | yes | Database host. |
| `port` | integer | yes | 1 to 65535. |
| `user` | string | yes | Database user. |
| `password` | string | yes | May be empty if the server accepts it. |
| `characters_db` | string | yes | Maps to `CHAR_DB_NAME`. |
| `world_db` | string | yes | Maps to `WORLD_DB_NAME`. |
| `realmd_db` | string | yes | Maps to `REALM_DB_NAME`. |
| `core_path` | string path | yes | CMaNGOS core tree; `~` is expanded, a relative path resolves against the config file's folder. |
| `dbc_path` | string path | yes | DBC directory; `~` is expanded, a relative path resolves against the config file's folder. |

Unknown tables and unknown keys are rejected. Two optional top-level keys, `mysql_client` and `mysql_dump_client`, name the MySQL program and its dump tool both sections use; empty means auto-detect `mariadb` then `mysql`, and `mariadb-dump` then `mysqldump`. The private `config.toml` is ignored; only the example is committed.

### CLI

- `cmangos-expansion-transfer validate --config PATH`
- `python -m cmangos_expansion_transfer validate --config PATH`
- `--config` is required; the tool never falls back to a default path.
- Exit codes: `0` success, `2` config or usage error, `3` schema/DB/DBC validation failure, `1` unexpected error.
- The summary goes to stdout; errors go to stderr.

### Report

`ValidationReport` contains `source: StackReport` and `target: StackReport`. Each `StackReport` contains `expansion`, `world_version`, `characters_required`, `realmd_required`, `creature_ai_version` and `dbc_files`.

A successful run prints a block per stack with the expansion, world version, creature AI version, characters and realmd revisions and DBC file count, then `Validation OK!`. A failed run stops at the first problem and prints it on one line, for example `tbc.characters: expected required_s2493_..., found required_s2492_...` or `/path/Spell.dbc: missing required DBC file`.

The `Config`, `DatabaseClient` and `ValidationReport` types are the interface later stories reuse; the CLI command stays `validate`.

## Migration and compatibility

- No data or schema migration: this is the first version, and the tool is read-only.
- `pyproject.toml` requires Python 3.11+ because `config.py` uses `tomllib`; older interpreters fail at install or start.
- `db.py` targets both MySQL 8+ and MariaDB 10.5+ through portable client options; there is no vendor-specific SQL.
- `schema.py` supports the CMaNGOS revision in `core_path`: if the core tree and database are out of step, validation reports the expected and found values. It never applies database updates.
- `dbc.py` supports the Classic, TBC and WotLK required DBC sets; this story only exercises TBC → Classic. The race/class sentinels reject a DBC set from the wrong expansion.
- The TOML format is new; unknown sections and keys are rejected. There is no `config_version` yet; add one before the first breaking format change.
- The tested platform is Linux; Windows paths and client executables are not validated in this story.

## Risks

- **Client differences (MySQL vs MariaDB).** Authentication plugins and option parsing can differ. Mitigation: portable options, no vendor-specific SQL, an explicit client path and clear stderr; test the same flow against both clients where available.
- **Credential exposure.** The password is written to a temporary defaults file. Mitigation: mode 0600, removed by the client context manager, never in argv. A hard kill can leave the file; accepted for a local admin tool.
- **Schema drift.** A CMaNGOS update can add or rename version columns. Mitigation: derive the expected revisions from the configured core tree and report expected and found; the tool needs an update if a table it reads disappears.
- **DBC identity.** Header checks and race/class sentinels catch a wrong-expansion set, not a custom DBC set. Mitigation: report the DBC path and required files; later mapping will validate IDs more deeply.
- **DBC parsing.** Header reads are cheap and `read_record_ids` is used only on the small race/class files. Mitigation: reject impossible record sizes and check the file size before reading IDs.
- **Timeout and TCP.** A 10-second timeout and forced TCP can fail on a slow or socket-only server. Mitigation: a clear error naming the stack; make the timeout configurable if real use needs it.
- **Privileges.** Validation needs SELECT on the version tables; a restricted user fails. Mitigation: name the database and show the client error; document the required grants.
- **Config format growth.** There is no `config_version` yet. Mitigation: add one before the first breaking change; unknown keys already fail.
- **Platform.** Linux is the tested platform; Windows paths and client executables are unvalidated. Accepted for this story.

## Test strategy

### Unit tests

- `tests/test_config.py` — valid config, missing section or key, wrong type, unknown key, invalid port, empty password, optional client path and `~` expansion.
- `tests/test_db.py` — explicit/mariadb/mysql/none client selection, defaults-file permissions and cleanup, argument construction, tab splitting, non-zero exit and timeout.
- `tests/test_schema.py` — fake core update directories, expected revisions, valid/behind/ahead schemas, missing directory, multiple required columns and wrong world prefix.
- `tests/test_dbc.py` — synthetic DBC headers, valid set, wrong magic, truncated header, wrong record size, missing file, wrong race/class sentinel and missing directory.
- `tests/test_validate.py` — valid pair, wrong pair, identical source/target, error propagation and report contents.
- `tests/test_cli.py` — parser, required `--config`, exit codes, stdout/stderr and `--help`.

All unit tests use the standard-library `unittest`, `tempfile` and `unittest.mock`; `subprocess.run` and `shutil.which` are faked. No MariaDB, real DBC files or network are needed.

### Integration checks

- Manual, against the real MariaDB and TBC/Classic stacks: copy `config.example.toml` to a private file, fill it in, run `validate`; expect one summary line per stack and exit 0.
- Run the same validation with a SELECT-only database user; success proves the story does not write.
- Perturb one config field, one schema version and one DBC file; expect the specific error and exit 2 or 3.
- If MySQL is available, repeat the valid case with `mysql_client = "mysql"` and `mysql_dump_client = "mysqldump"`; otherwise record MySQL as untested, as noted in Risks.
- No automated test connects to a live database.

### Commands

- `./check.sh` runs `compileall` and `python3 -m unittest discover -s tests -t .`.
