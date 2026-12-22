# Functional analysis: Configure source and target

## Context

Epic 01 copies one eligible TBC character into a Classic character database. Before the tool can plan or apply a copy, it must know which TBC source and which Classic target to use, and it must be sure both are the databases and DBC sets the admin intended. A wrong target or a mismatched schema could corrupt the Classic character database.

This story gives the admin one explicit place to describe the source and target, and makes the tool refuse to continue before any character data is read or written when the configuration, database schemas or required DBC files are not valid.

## Users and actors

- **Admin (primary):** writes the TOML file, chooses the TBC source and Classic target, and runs the validation. Needs a clear pass/fail result and a specific reason when something is wrong.
- **TBC source stack:** the character, world and realmd databases plus the DBC set the tool validates. Read-only in this story.
- **Classic target stack:** the character, world and realmd databases plus the DBC set the tool validates before any later copy. No writes in this story.
- **Maintainer:** adds or adjusts validation rules when CMaNGOS schemas change; needs deterministic errors and tests.

## Desired behaviour

The repository ships a `config.example.toml` with `source` and `target` sections. The keys mirror the CMaNGOS database configuration (`MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USERNAME`, `MYSQL_PASSWORD`, `MYSQL_PATH` (optional), `CHAR_DB_NAME`, `WORLD_DB_NAME`, `REALM_DB_NAME`, `CORE_PATH`) and add the DBC directory. The example leaves the machine-specific values empty and maps each key to its CMaNGOS name in a comment. The admin copies it to a private file and fills in the values; the tool does not load a default config path, and the private file is not committed.

The admin runs the validation command with that file. Before any character data is read or written, the tool checks that:

- the file exists, parses, and contains every required field with a value of the right type;
- the source is TBC and the target is Classic;
- both database connections work and expose the supported character, world and realmd schema versions;
- both DBC directories exist and contain the required DBC files.

The tool does not guess whether a value is a placeholder; it validates the value itself, so a real host, user or database name that happens to match an example is accepted.

On success the command prints a short summary of the source and target, the detected database versions and the DBC sets, then exits successfully. On failure it prints the specific problem with the first invalid section or field it finds, exits non-zero, and does not read character rows or write anything.

## Requirements

1. The repository ships a committed `config.example.toml` with `[source]` and `[target]` sections and no real credentials.
2. Each section names the expansion, host, port, user, password, characters database, world database, realmd database, core path and DBC directory, with the keys mapped to their CMaNGOS configuration names. Two optional top-level keys name the MySQL program and its dump tool that both sections use.
3. The admin validates a configuration by passing an explicit config path; the tool never falls back to a default path or a committed config.
4. The tool rejects a configuration that is missing, unreadable, not valid TOML, missing a required section or key, or has a value of the wrong type, and names the offending section and key.
5. The tool requires the source expansion to be TBC and the target expansion to be Classic for this story.
6. The tool connects to both stacks and confirms the supported character, world and realmd schema versions; a failure names the stack and database.
7. The tool validates both DBC directories and the required DBC files; a failure names the missing or unreadable file.
8. The tool does not infer placeholders from values; it validates the actual values.
9. On success, the tool prints a summary of the source and target, the detected database versions and the DBC sets, and exits successfully.
10. On failure, the tool exits non-zero and does not read character rows or write to either database.

## Out of scope

- Reading, planning or writing character data; this story only validates the source and target.
- Deriving config values from existing CMaNGOS config files; the admin fills in the TOML explicitly.
- Interactive setup, a GUI or a config wizard.
- Remote database tunnels, SSH or cross-host orchestration.
- Creating, migrating or repairing databases or DBC files.
- Schema support outside the configured TBC source and Classic target.
- Account mapping, name-collision checks, backups and receipts; those belong to later stories.
- Deep content validation of every DBC record; this story checks that the required files are present and readable.

## Acceptance checks

- [x] With a valid TBC source and Classic target config, the validation command prints the source, target, database versions and DBC sets, and exits 0.
- [x] Running the command without `--config` fails with a clear message and does not load a default path.
- [x] With a missing, malformed, incomplete or wrongly typed config, the command names the offending section and key, exits non-zero, and does not modify either database.
- [x] With an unreachable database or a mismatched schema version, the command names the stack and database, exits non-zero, and does not modify either database.
- [x] With a missing or unreadable required DBC file, the command names the file, exits non-zero, and does not modify either database.
- [x] The committed example config has both `[source]` and `[target]` sections and no real credentials.
- [x] With no client configured, the tool uses `mariadb` or `mysql` and `mariadb-dump` or `mysqldump`; a configured client or dump client is used as given; if either is unavailable, it fails with a clear message before touching either database.
- [x] A real host, user or database name that happens to match an example value is accepted; the tool does not guess placeholders.
