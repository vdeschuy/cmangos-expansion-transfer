# Technical analysis: Plan a TBC to WotLK copy

## Summary

The planning pipeline is direction-agnostic except for row shape: `decide_character` returns rows with the source's columns, while the WotLK target lacks four TBC columns (`item_instance.itemTextId`, `character_pet` loyalty/training fields) and the `item_text` table. Read each target table's columns once in `plan/build.py` and project every decision's target values onto its target table's columns. No other production behavior changes.

## Current implementation

- `plan/build.py::gather_content` reads only the `characters` column names through `db.py::read_column_names` and builds `CharacterRowTarget`.
- `plan/decisions/__init__.py::decide_character` returns the merged decisions filtered by target and source table names; `target_values` dictionaries are not filtered by target columns.
- `plan/directions/tbc_to_wotlk.py` already holds the direction's dropped tables and not-transferred categories.
- `item_text` is absent from the WotLK schema; `tables_missing_from_target` already reports a planned table the target lacks.
- Schema deltas checked against both base schemas: TBC → WotLK target-only columns (`characters` knownCurrencies/power6/power7/specCount/activeSpec, `character_action.spec`, `character_queststatus.itemcount5/6`, `item_instance.playedTime/text`) have WotLK defaults; TBC-only columns on planned tables are `item_instance.itemTextId` and `character_pet.loyaltypoints/loyalty/xpForNextLoyalty/trainpoint/teachspelldata`.

## Proposed changes

### Target column projection

- `src/cmangos_expansion_transfer/db.py` — add `COLUMN_NAMES_BY_TABLE_QUERY` and `read_column_names_by_table(client, database, table_names) -> dict[str, tuple[str, ...]]`, one ordered `information_schema.COLUMNS` query for the requested tables; no query when the list is empty.
- `src/cmangos_expansion_transfer/plan/build.py` — replace the per-table `read_column_names` call in `gather_content` with `read_column_names_by_table(target_client, target.characters_db, PLANNED_TABLES)`; derive `CharacterRowTarget.columns` from its `characters` entry and put the mapping on `PlanContent`; pass it to `decide_character`.
- `src/cmangos_expansion_transfer/plan/decisions/__init__.py` — add `target_columns_by_table: Mapping[str, tuple[str, ...]] | None = None` to `decide_character`. When supplied, project each non-dropped decision's `target_values` to the columns of the target table (unchanged when a table is absent from the mapping or the argument is `None`). Keep the existing target/source table filtering.

### Tests

- `tests/test_db.py` — `read_column_names_by_table` groups rows by table in query order and issues no query for an empty table list.
- `tests/plan/decisions/test_compose.py` — `decide_character(..., target_columns_by_table=...)` removes a source-only column from a written row and leaves target-unmapped decisions alone when the mapping is `None`.
- `tests/plan/test_plan.py` — update `BuildCharacterPlanTest` for `read_column_names_by_table` and the new `decide_character` argument; add a TBC → WotLK build case whose target tables exclude `item_text`, asserting the report drops `item_text` and carries the TBC → WotLK direction entries while `decide_character` receives the column map.
- Existing golden snapshot and Classic/TBC tests remain unchanged because direct `decide_character` calls leave `target_columns_by_table` as `None`.

## Data and interfaces

- New `db.py::read_column_names_by_table` returns a mapping of table name to ordered column-name tuples.
- `plan/build.py::PlanContent` gains `target_columns_by_table: dict[str, tuple[str, ...]]`; `decide_character` gains an optional `target_columns_by_table` argument defaulting to `None`.
- No CLI, config, report format, exit code or persisted data change; `item_text` already appears in the report as a dropped table when the target lacks it.

## Migration and compatibility

No migration. Existing directions and hand-built fixtures pass no column map and keep current values; the `target_columns_by_table` query adds one `information_schema` read per plan. The target-shaped rule also covers the WotLK → TBC columns without direction-specific branches.

## Risks

- **Extra schema query.** One column-name query across the planned tables per plan; accepted because target schemas now differ per table and the existing per-table columns are needed once. The query is read-only and small.
- **Column names that are not target columns.** A rule that adds an unexpected column is omitted from the written row, matching the target-decides-structure rule; tests pin the TBC-only columns removed.
- **No live plan yet.** The live TBC → WotLK plan is deferred with live acceptance; unit tests use synthetic target column maps and the existing schema base files to pick the WotLK delta.

## Test strategy

- `./check.sh`.
- Unit tests above; existing direction and snapshot tests remain green.
- Deferred live check: with a TBC-source/WotLK-target config, `plan` writes a report with WotLK-shaped rows and leaves both databases unchanged.
