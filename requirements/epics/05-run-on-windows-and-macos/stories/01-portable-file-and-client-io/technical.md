# Technical analysis: Portable file and database client I/O

## Summary

Two production paths depend on host text defaults. Write the report as bytes so no platform translates newlines, and pass an explicit UTF-8 encoding plus `--default-character-set=utf8` to every MySQL/MariaDB client subprocess. No other production behaviour changes.

## Current implementation

- `plan/build.py::write_report_file` opens the report with `open("x", encoding="utf-8")` and writes the string; on Windows text mode translates `\n` to `\r\n`.
- `apply/review_plan.py::read_reviewed_report` reads bytes and `require_reviewed_report` compares against `render_report(character_plan).encode("utf-8")`, so CRLF report bytes will not match.
- `db.py::DatabaseClient._run` and `execute_script` build the client command without a character-set option; `_run_command` calls `subprocess.run` with `text=True` and no `encoding`, using the host locale.
- `apply/backup_characters.py::write_characters_dump` builds the dump command without a character-set option and calls `subprocess.run` with `text=True` and no `encoding`; it already uses `--result-file`, which avoids Windows stdout newline conversion for the dump itself.

## Proposed changes

- `src/cmangos_expansion_transfer/plan/build.py` — `write_report_file` opens with mode `"xb"` and writes `report_text.encode("utf-8")`. Keep the `FileExistsError` and `OSError` handling and messages unchanged.
- `src/cmangos_expansion_transfer/db.py` — name the shared charset option in `CLIENT_CHARACTER_SET_OPTION`, add it to the batch command returned by `_base_command` used by `_run` and `execute_script`; call the runner with `encoding="utf-8"` (alongside the existing `text=True`) in `_run_command`.
- `src/cmangos_expansion_transfer/apply/backup_characters.py` — use `CLIENT_CHARACTER_SET_OPTION` in the dump command and pass `encoding="utf-8"` to the runner call.
- No change to config, CLI, report rendering, write/transaction SQL, backup marker handling or direction policies.

## Data and interfaces

No new types, config keys, options, report fields or exit codes. The client commands gain one fixed option; the runner calls gain one fixed keyword argument. File bytes are now defined as UTF-8 with LF regardless of platform.

## Migration and compatibility

No migration. Existing Linux output and report bytes are unchanged because text mode already used LF and UTF-8; Windows and macOS now match. `--default-character-set=utf8` matches the SQL's existing `USING utf8` literals.

## Risks

- **Dump encoding:** specifying the client character set changes the dump's text charset if the server previously negotiated a different default; `utf8` matches the CMaNGOS schemas and the tool's existing SQL literals. The live restore check remains deferred.
- **Unicode decode errors:** strict UTF-8 decoding surfaces corrupt client output as an error instead of silently mis-decoding; this matches the Linux default and is preferable to locale guesswork.
- **Approval and live runs:** Windows/macOS live acceptance is deferred under the standing waiver; unit tests cover the command flags, runner encoding and report bytes.

## Test strategy

- `tests/plan/test_plan.py` — `write_report_file` writes exact UTF-8 bytes with LF and still refuses an existing file.
- `tests/apply/test_review_plan.py` — a report written by `write_report_file` passes `require_reviewed_report` after `read_reviewed_report`.
- `tests/test_db.py` — dedicated query and script tests assert `--default-character-set=utf8` and `encoding="utf-8"`; script input remains the exact text.
- `tests/apply/test_backup_characters.py` — a dedicated dump test asserts `--default-character-set=utf8` and `encoding="utf-8"`.
- `./check.sh`.
