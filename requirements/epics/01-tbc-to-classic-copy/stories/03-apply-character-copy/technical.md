# Technical analysis: Apply one character copy

## Summary

This story adds a write path. `apply` rebuilds the plan with the same code `plan` uses, refuses when the rendered report differs from the reviewed file, refuses while a target realm answers on its world port, dumps the target characters database, writes the character in one transaction under new identifiers and prints what it wrote. The source database stays read-only.

## Current implementation

| Area | Files and symbols | Notes |
| --- | --- | --- |
| Configuration | `config.py` — `Config`, `StackConfig`, `load_config` | No realm name; the target realmd holds the realms. |
| Database client | `db.py` — `DatabaseClient.query`, `execute_script`, `find_mysql_client`, `find_dump_client`, `open_stack_clients`, `read_table_engines`, `read_nullable_columns_by_table`, `read_column_names`, `read_table_rows` | One statement per client process, `-e` argument, 10 s query timeout; `execute_script` sends a script on stdin with a 120 s timeout. One client program serves both stacks. |
| Stack validation | `validate/command.py` — `require_valid_config`, `validate_stacks` | Called by `build_character_plan` before any character read. |
| Plan build | `plan/command.py` — `plan`, `build_character_plan`, `require_eligible_character`, `find_target_character`, `tables_missing_from_target` | Takes the clients the caller holds open; returns `CharacterPlan`; writes nothing. |
| Classification | `plan/classify/` — `classify_character`, `Classification`, `PlanEntry`, `RowToWrite`, `merge_classifications` | Produces itemised losses, kept counts and the rows to write, so `apply` never re-derives a decision. |
| Source reads | `plan/character.py` — `read_source_character`, `CHARACTER_GUID_TABLES`, `OWNER_KEYED_TABLES`, `PET_CHILD_TABLES` | Row dicts keyed by column name, values as text. |
| Report | `plan/report.py` — `render_report` | Deterministic Markdown, sorted lists, no timestamp, no absolute path beyond the one the admin passed. |
| CLI | `cli.py` — `main`, `_build_parser`, `_format_plan_summary` | `validate` and `plan` only at the story's start; `TransferError.exit_code` drives the process code. |

Three gaps this story has to close: the plan carries no row values (`apply` cannot write from `PlanEntry` alone), the database client cannot run a transaction, and nothing checks whether a server is running.

## Proposed changes

### Rebuilding the reviewed plan

- `plan/command.py`: `build_character_plan(config, character_name, account_name, source_client, target_client)` takes the two clients instead of opening them. `plan()` opens them through a new `open_stack_clients(config)` context manager and keeps its current signature minus the replacement flag.
- `plan/command.py`: `require_free_target_name(character_name, existing)` loses its `replace_existing` parameter and always refuses a taken name; `cli.py` loses the `--replace-existing` flag on `plan`. Story 02's functional and technical analyses and the README are amended with this story, because the flag now promises a copy that can never be applied.
- `plan/command.py`: `open_stack_clients(config)` yields `(source_client, target_client)` from `find_mysql_client(config.mysql_client)`, so `plan` and `apply` share one lifetime rule, one client program and one cleanup path.
- `apply/command.py`: `apply(config, character_name, account_name, report_path, backup_path)` runs these steps in this order, and the first failure ends the run:
  1. `require_valid_config(config)`.
  2. File checks: the reviewed report must exist and be readable, the backup path must not exist, and its directory must exist. Each failure is a `ConfigError`, exit 2.
  3. Open both clients, then `build_character_plan`, which runs `validate_stacks`, eligibility and classification. Errors keep their current exit codes.
  4. Compare: `render_report(character_plan).encode("utf-8") == report_path.read_bytes()`. A mismatch is a `ValidationError` naming the report path and saying the data no longer matches the reviewed plan, exit 3.
  5. Probe the target realms (below).
  6. Read the storage engines of the tables to write and refuse a missing or non-InnoDB table.
  7. Dump the target characters database (below).
  8. Write in one transaction (below) and print the summary.

Step 4 reads bytes, not text, so a report edited on another platform still compares exactly. The rebuild in step 3 refuses a target name that another character holds, naming that character, so a successful apply always creates a character rather than replacing one.

### Row-level plan

`PlanEntry` names a loss; it does not hold the values a write needs, and its `note` is prose. Adding a second, `apply`-side interpretation of the same rows would let the write diverge from the report. Instead the classifiers emit the rows they keep, beside the entries they already emit.

- `plan/classify/entries.py`: new `RowToWrite(table_name, columns)` where `values` is the whole row with every mapping and reset already applied; `Classification` gains `rows_to_write: tuple[RowToWrite, ...]`; `merge_classifications` concatenates rows in the same order it concatenates entries. `entries` and `kept_by_table` keep their current meaning, so the report does not change.
- `plan/classify/child_tables.py`: `classify_reference_rows` emits a row for a kept reference and for a mapped one, with `id_column` set to the target ID; a dropped reference emits no row.
- `plan/classify/actions.py`: macro and kept spell or item buttons emit rows with `action` set; unsupported types and dropped buttons emit none.
- `plan/classify/items.py`: kept and mapped items emit rows with `itemEntry`, cleared `enchantments`, cleared `randomPropertyId`, and zeroed `creatorGuid` and `giftCreatorGuid`; their inventory, gift, loot and text rows emit as they do today, with `character_inventory.item_template` and `character_gifts.entry` set to the item's target entry so a mapped item leaves no stale entry beside it. A bag dropped with its contents emits neither the bag nor the contents.
- `plan/classify/pets.py`: a kept or mapped pet emits its row with `entry` set to the target creature and `abdata` rewritten slot by slot; its declined name, spells and auras emit rows; pet cooldowns emit none.
- `plan/classify/kept_tables.py`: every row of a table the copy carries unchanged is emitted as is.
- `plan/classify/character_row.py`: emits one row for `characters` with the target columns kept from the source and these values replaced:

| Columns | Value | Reason |
| --- | --- | --- |
| `guid` | source value, replaced at write time | new identifier |
| `account` | target account ID | the copy belongs to the named account |
| `position_x`, `position_y`, `position_z`, `map`, `orientation`, `zone` | target starting location | the report names this location |
| `trans_x`, `trans_y`, `trans_z`, `trans_o`, `transguid` | `0` | no vehicle or transport in progress |
| `taxi_path`, `taximask` | empty | TBC taxi nodes and paths have no Classic meaning |
| `health`, `power1`–`power5` | `2147483647` | above every maximum, so the load path clamps to the real maximum (`Player.cpp` load, `SetHealth(savedhealth > GetMaxHealth() ? GetMaxHealth() : savedhealth)`) |
| `online`, `is_logout_resting`, `rest_bonus`, `cinematic`, `drunk`, `dungeon_difficulty` | `0` | fresh session |
| `playerFlags` | `0` | no GM or AFK flag carries over |
| `logout_time`, `death_expire_time`, `resettalents_cost`, `resettalents_time`, `grantableLevels`, `fishingSteps` | `0` | no timer or stored cost carries over |
| `watchedFaction` | `4294967295` | the column is unsigned; `-1` is stored as its 32-bit value, as the core does |
| `equipmentCache`, `arenaPoints` | empty or `0` where the column exists | recomputed or unavailable |
| `deleteInfos_Account`, `deleteInfos_Name` | `NULL`, `NULL` | never a deleted-character record |
| `deleteDate` | `NULL` | the core treats any non-NULL value older than the keep window as a deleted character and removes it at startup |
| `at_login`, `extra_flags` | `0` | no pending flag or custom flag |
| `ammoId` | plan decision: kept, mapped or `0` | already decided by the plan |

The reset table is a constant filtered by the target's columns, so a Classic target skips `dungeon_difficulty` and `arenaPoints` without a second list.

- `plan/classify/composition.py`: `classify_character(source, source_index, target_index, start_location, target_columns, target_tables)`.
- `plan/model.py`: `CharacterPlan` gains `rows_to_write`, so `apply` writes exactly the rows the report classified and never re-derives them.
- `plan/command.py`: `build_character_plan` reads the target tables (name and engine) next to the target column names and extends `dropped_tables` with every source table the target does not have (`character_declinedname` for a Classic target), with the reason "the target characters database has no such table". Such a table's rows are not emitted and its name leaves the kept table list. This closes a gap story 02 left: today a TBC character with a declined name reports one kept row in a table Classic cannot hold.

Tests for `plan/classify/` assert rows as well as entries, so each rule is pinned twice: the report entry and the written values.

### Writing rows

No table in the target characters database uses `AUTO_INCREMENT`; the core allocates identifiers itself. `apply` does the same, from the current maximum, so the new identifiers are known before the first insert and the target identifier can be printed.

- `apply/target_identifiers.py`: `IdentifierColumn(table_name, column_name, space, only_if_known=False)` and one `IDENTIFIER_COLUMNS` tuple covering `characters.guid`, `guid` on every copied `character_*` table, `item_instance.guid` and `owner_guid`, `character_inventory.item` and `bag`, `character_gifts.item_guid`, `item_loot.guid`, `item_instance.itemTextId`, `item_text.id`, `character_pet.id` and `owner`, `character_pet_declinedname.id`, and `pet_aura.guid`, `pet_spell.guid`, `pet_spell_cooldown.guid`.
- Two conditional columns, `character_aura.caster_guid` and `character_aura.item_guid`, are remapped only when the value matches a source identifier of the copy. A caster or item outside the copy is left alone; the client ignores an unknown GUID.
- `apply/target_identifiers.py`: `allocate_identifiers(target_client, characters_db, source_character, rows)` reads `MAX(column)` per space (`characters.guid`, `item_instance.guid`, `item_text.id`, `character_pet.id`), then hands out consecutive values in ascending source order: `TargetIdentifiers(source_guid, character, items, item_texts, pets)`. `apply_identifiers(row, identifiers)` rewrites the columns above, and treats `0` as "no reference".
- `apply/write.py`: `WritePlan(statements, target_identifiers, rows_by_table)` built from the planned rows: one `INSERT` per row, `NULL` for `None`, a hex string literal for everything else, and SQL `NULL` for the text `NULL` only in a column the target declares nullable (a `NULL` in a `NOT NULL` column is a real four-letter value). Nullability comes from `read_nullable_columns`, a new `db.py` helper over `information_schema.COLUMNS`.
- `apply/write.py`: `write_character(target_client, characters_db, write_plan)` sends one script on stdin: `START TRANSACTION;`, the inserts, `COMMIT;`. A client error closes the connection with the transaction open, so MySQL rolls it back; the tool reports the client's message and prints no summary. After the script, one `SELECT guid FROM characters WHERE guid = <new>` proves the commit before the summary.
- `db.py`: `execute_script(database, script, timeout_seconds)` runs the client without `-e` and with `input=script`, reusing the defaults file; `read_nullable_columns` shares the `information_schema` query shape with `read_column_names`.
- `apply/target_identifiers.py`: an identifier in a mandatory column that the copy does not own, or a row with no columns, is a `ValidationError` (exit 3), not a `ValueError` that would escape the CLI boundary.
- `apply/write.py`: `require_transactional_engines(table_engines, written_tables)` refuses the run (exit 3) when a table it will write is missing or not InnoDB, before the dump runs. MySQL cannot roll back MyISAM rows, so without this check the all-or-nothing promise would be false. The live write set is InnoDB today; `character_spell_cooldown` and `character_forgotten_skills` are MyISAM but are not written.

Order inside the script: `characters`, pets, pet children, items, item texts, the remaining child tables. No foreign keys exist in this schema, so the order is for readability, not integrity.

### Realm probe and backup

- `apply/probe_realm.py`: `read_realms(client, realmd_db)` returns `RealmSummary(id, name, address, port)` from `realmlist`; `require_realms_stopped(realms, connect=socket.create_connection)` tries each `(address, port)` with a two-second timeout. An answered connection is a `ValidationError` naming the realm and port; a refused connection, a timeout or `OSError` means stopped; `socket.gaierror` is a `ConfigError` naming the realm and address.
- The probe reads the realms after the plan rebuild, from the target realmd, so the addresses are the ones the Classic client would use. Both live realmds hold one realm each; a multi-realm realmd is treated conservatively — any realm that answers refuses the run. A realmd with no realm is a `ConfigError`, because the check would otherwise pass on the one input where it proves nothing.
- The dump program comes from `find_dump_client(config.mysql_dump_client)`, the second top-level client key.
- `apply/backup_characters.py`: `write_characters_dump(client, backup_path, client_path, runner=subprocess.run)` runs the dump client with the same defaults file, `--protocol=TCP`, `--single-transaction` and `--result-file=<backup_path>`, then `require_complete_dump(backup_path)` checks the file exists, is non-empty and ends with the client's `-- Dump completed` line. A missing parent directory or an existing file is a `ConfigError` from `apply/files.py`; a non-zero client, a timeout or an incomplete file is a `ValidationError`, exit 3, and the partial file is removed so a retry is not blocked.
- The dump writes straight to `--result-file` with a 600-second timeout, so a real characters database never passes through memory; only the client's stderr is captured, for the error message.

Tests inject the `connect` callable and the dump `runner`, so no test opens a socket or runs a real dump. `test_probe_realm.py` covers answered, refused, timed-out and unresolvable addresses and a two-realm realmd; `test_backup_characters.py` covers a complete dump, a truncated dump, a failing client, a missing directory and the removed partial file.

### Terminal summary and CLI

- `apply/model.py`: `ApplySummary` is a frozen dataclass with `character_name`, `source_guid`, `target_guid`, `account_name`, `backup_path`, `rows_written` and `tables_written`.
- `apply/command.py`: `apply(config, character_name, account_name, report_path, backup_path)` returns an `ApplySummary` built after the write commits, from the identifiers and the written rows. Nothing is written to disk after the commit.
- `cli.py`: an `apply` subcommand with `--config`, `--character`, `--account`, `--report` and `--backup`, next to `plan`; `plan` loses `--replace-existing`. `_format_apply_summary` prints four lines: the character and target GUID, the account, the backup path, and `written: <n> rows in <m> tables`. The plan's kept, mapped, dropped and reset counts stay `plan`'s output.
- `apply/__init__.py` re-exports `apply` and `ApplySummary`, following the package-root rule from story 02.

Dropping the receipt means the run leaves no record beyond the backup and the terminal. That is accepted: the plan report remains the review record, the backup holds the pre-run database, and the written character is its own record of what was created.

## Data and interfaces

- CLI: `plan --config PATH --character NAME --account NAME --report PATH` (no replacement flag) and `apply --config PATH --character NAME --account NAME --report PATH --backup PATH`.
- Exit codes are unchanged: 0 success, 2 config or usage, 3 validation, eligibility, mismatch, dump or write failure. `DbError` already subclasses `ValidationError`, so a failed script needs no new class.
- New and changed types:

| Type | Module | Fields or signature |
| --- | --- | --- |
| `RowToWrite` | `plan/classify/entries.py` | `table_name`, `values: dict[str, str \| None]` |
| `Classification` | `plan/classify/entries.py` | adds `rows_to_write: tuple[RowToWrite, ...]` |
| `IdentifierColumn` | `apply/target_identifiers.py` | `table_name`, `column_name`, `space`, `only_if_known` |
| `TargetIdentifiers` | `apply/target_identifiers.py` | `source_guid`, `character`, and `items`, `item_texts`, `pets` as `dict[int, int]` |
| `WritePlan` | `apply/write.py` | `statements`, `target_identifiers`, `rows_by_table` |
| `RealmSummary` | `apply/probe_realm.py` | `id`, `name`, `address`, `port` |
| `ApplySummary` | `apply/model.py` | `character_name`, `source_guid`, `target_guid`, `account_name`, `backup_path`, `rows_written`, `tables_written` |

- New and changed functions:

| Function | Module | Change |
| --- | --- | --- |
| `build_character_plan` | `plan/command.py` | takes `source_client` and `target_client`; loses `replace_existing` |
| `open_stack_clients` | `db.py` | new context manager yielding both clients |
| `require_free_target_name` | `plan/command.py` | loses `replace_existing`, always refuses a taken name |
| `classify_character` | `plan/classify/composition.py` | takes `target` (a `CharacterRowTarget`) and `target_tables` |
| `execute_script` | `db.py` | new, runs a script on stdin with a timeout |
| `read_nullable_columns_by_table`, `read_table_engines` | `db.py` | new, one `information_schema` query each for a set of tables |
| `write_characters_dump`, `require_complete_dump` | `apply/backup_characters.py` | new; the dump removes its partial file on failure |
| `read_reviewed_report` | `apply/review_plan.py` | new; returns the reviewed bytes |
| `require_absent`, `require_parent_directory` | `apply/files.py` | new; the two output-path checks |
| `tables_missing_from_target` | `plan/command.py` | new; the dropped-table rows for absent tables |
| `read_realms`, `require_realms_stopped` | `apply/probe_realm.py` | new |
| `allocate_identifiers`, `apply_identifiers` | `apply/target_identifiers.py` | new |
| `build_write_plan`, `write_character` | `apply/write.py` | new |

- `config.py`: the client keys move out of each stack section to two optional top-level keys; see story 01's technical analysis.
- `db.py`: `read_column_names` stays; `read_nullable_columns_by_table` and `read_table_engines` share its `information_schema` shape rather than duplicating the SQL.

## Migration and compatibility

- No database schema or data migration. `apply` creates rows; it changes no table definition.
- A report written before this version cannot be applied after it: the target-character line is gone, and a table the target lacks moves from the kept list to the dropped list. The byte comparison refuses the old file, so the admin plans again and reviews the new report. The README says plan and apply must come from the same version.
- `plan --replace-existing` disappears, so a script that passes it stops with argparse's usage error and exit 2. Nothing silently changes behaviour.
- A config that still names `mysql_client` inside a section is refused as an unknown key; the two top-level keys replace it.
- Story 02's functional requirement 6 and its acceptance check are amended in the same change as this story's code, together with the epic's scope and done criteria and the brief's replacement sentence.
- The identifier column list and the `characters` reset table follow the CMaNGOS schema. A renamed column surfaces as a failed `INSERT` and a rolled-back transaction, not as a silent partial copy; a column that disappears from the target is filtered out like any target-only difference.

## Risks

| Risk | Mitigation |
| --- | --- |
| A written table on MyISAM cannot roll back, so a mid-script failure leaves a partial character. | `require_transactional_engines` refuses any non-InnoDB table in the write set. The two MyISAM tables in the live schema are not written. |
| The realm probe misses a server that listens on a different address than the realmd advertises, or is blocked by a firewall. | The probe uses the address the client would use; the README keeps "stop the server" as the admin's rule, and a second run is refused by the now-taken name. |
| A service other than `mangosd` holds the realm port, so the run is refused although the server is stopped. | Accepted: a false refusal costs a retry, a false pass corrupts the copy. |
| `2147483647` is stored as health until the character logs in. | The load path clamps it to the real maximum and the next save writes that value; story 04 logs in and out before verification ends. |
| A `NOT NULL` text column that holds the four letters `NULL` would be written as SQL `NULL`. | Rendering treats `NULL` as SQL `NULL` only in nullable columns; no copied column holds that text. |
| Something else allocates identifiers between the `MAX` read and the insert. | The target server is stopped for the whole run, the `MAX` reads precede the transaction, and the post-commit `SELECT` proves the row. |
| `character_aura.caster_guid` belongs to a creature or another player and is rewritten by mistake. | It is remapped only when the value equals the source character's GUID; the player high-guid is zero, so the 64-bit value is the low GUID. |
| The row-level refactor changes the plan report without anyone noticing. | The row model lands with the report byte-identical for the same data; the absent-table change then moves the four tables Classic lacks from kept to dropped, and that diff is reviewed once. Every classifier rule is asserted twice, as entry and as row. |
| The byte comparison refuses a report over a harmless change, such as a renamed target record. | Accepted: the admin re-plans and re-reviews, which is the point of the comparison. |
| The run keeps no durable record of the identifiers it created. | Accepted: the plan report is the review record, the backup holds the pre-run database, and every created row is reachable from the new character GUID the summary prints. |
| This install carries playerbot and ahbot tables the core schema does not define. | The copy list names core tables only; unknown tables are never read or written. |

## Test strategy

- Unit tests only, as in stories 01 and 02: a fake `DatabaseClient` that answers canned rows and records every script it is given, an injected `connect` for the probe, and an injected `runner` for the dump. `check.sh` keeps passing without a running server.
- `test_classify.py`: every classifier asserts its rows next to its entries — mapped spell keeps its row under the target ID, dropped quest emits none, cleared enchant emits the row with empty `enchantments`, a dropped bag emits neither bag nor contents, a pet's `abdata` slots follow their spells.
- `test_plan.py`: the plan helpers — eligibility, account, target name, the absent-table list and the summary.
- `test_report.py`: the rendered report for a fixed plan stays byte-identical while the row model lands, which is the guard for the refactor; the absent-table change updates the expected text once, by one line.
- `test_target_identifiers.py`: the four maxima are read in one query; allocation starts after each maximum in ascending source order; `0` stays `0`; `caster_guid` is rewritten only for the character's own GUID; an unknown identifier is a `ValidationError`.
- `test_write.py`: hex literals, `NULL` for `None`, `NULL` for the text `NULL` only in nullable columns, statement order, `START TRANSACTION` and `COMMIT` around the inserts, and a refusal when a written table is not InnoDB.
- `test_probe_realm.py`: answered, refused, timed out and unresolvable; the message names the realm and port.
- `test_backup_characters.py`: complete dump, missing completion line, failing client, missing parent directory, and no partial file left behind.
- `test_apply.py`: the step order, a mismatched report or a failed probe or a non-InnoDB table writing no script, and the summary.
- `test_cli.py`: `apply` arguments, `plan` rejecting `--replace-existing`, and the four summary lines.