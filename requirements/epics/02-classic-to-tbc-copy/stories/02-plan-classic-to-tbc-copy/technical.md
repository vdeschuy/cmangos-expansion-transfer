# Technical analysis: Plan a Classic to TBC copy

## Summary

The planning pipeline is direction-agnostic: eligibility, content catalogs, resolution, enchantment layout translation and reporting read the target expansion or catalogs. This story adds the Classic → TBC direction, makes the source reader tolerate tables the Classic schema lacks, and fixes one item bug found while covering the upward layout: a cleared random property must not copy its property-slot enchants. Stack validation, eligibility, report format, CLI and persistence stay as in epic 01.

## Current implementation

- `plan/directions/__init__.py` knows only TBC → Classic; `plan/build.py::gather_content` resolves through `direction_for`.
- `plan/character.py::read_source_character` queries every child table unconditionally, so a Classic source fails on four tables TBC has and Classic lacks: `character_declinedname`, `character_pet_declinedname`, `character_queststatus_daily`, `character_queststatus_monthly`.
- `plan/decisions/__init__.py::_without_absent_tables` filters only by target tables; those four would appear in `kept_by_table` with zero rows.
- `plan/decisions/items.py::_item_adjustments` gives `translate_enchantments` the source `randomPropertyId` even after `_clear_random_property` zeroes it, so a dropped Classic property still copies slots 3-5 into TBC slots 8-10.
- `plan/enchantments.py::translate_enchantments` already maps Classic's 7-slot layout (random slots 3-5) to TBC's 11-slot layout (random slots 8-10); `CharacterRowTarget.expansion` already carries the target.
- Schema differences among planned tables: Classic has five honor/rank columns TBC lacks; TBC-only `characters` columns and `item_loot.suffix` have database defaults (checked in the base schemas). Classic-only `character_forgotten_skills` and `character_honor_cp` have no TBC equivalent.
- `tests/plan/test_directions.py` covers only TBC → Classic; the upward reader, item and enchantment cases are untested.

## Proposed changes

### Direction and registry

- New `plan/directions/classic_to_tbc.py` — `DROPPED_TABLES` (`corpse`, `character_battleground_data`, `character_forgotten_skills`, `character_honor_cp`, `character_instance`, `character_social`, `pvpstats_players`, `character_stats`) and `NOT_TRANSFERRED` (Guild, Group, Mail and auction, Account-level, Talents, Honor and rank, Server state), then `DIRECTION` for `CLASSIC → TBC`.
- `plan/directions/__init__.py` — `DIRECTIONS` becomes a tuple of both directions; `direction_for` scans it and raises `ConfigError` when none matches; export `TransferDirection` and `direction_for` via `__all__`.

### Source schema, report and items

- `plan/character.py` — add `SourceCharacter.existing_tables: frozenset[str] | None = None` (`None` for hand-built fixtures; a database read records the tables that exist). `read_source_character` calls `read_existing_tables` once, skips absent tables for both row and ID queries, and passes only present child tables plus `characters` to `read_column_types_by_table`.
- `plan/decisions/__init__.py` — `decide_character` passes `source.existing_tables` to `_without_absent_tables`: decisions stay filtered by target tables, reported table counts by target and known source tables.
- `plan/decisions/items.py` — pass the surviving `randomPropertyId` from `target_values` to `translate_enchantments`.

### Tests

- `tests/plan/test_directions.py` — Classic direction reasons and non-empty category notes; every `SUPPORTED_PAIRS` pair resolves and every other pair is refused; import `SUPPORTED_PAIRS` from the `validate` package root.
- `tests/plan/test_character.py` — only existing tables are queried on both row and ID paths, the existence query receives `PLANNED_TABLES`, column types receive existing tables, and absent tables yield empty fields.
- `tests/plan/decisions/test_compose.py` — a source-absent table leaves the counts while present tables and generated `characters`/`character_homebind` rows remain.
- `tests/plan/test_enchantments.py`, `tests/plan/decisions/test_items.py` — Classic 7-slot → TBC 11-slot translation, untouched TBC slots stay zero, a cleared slot is named by its target slot, and a dropped random property leaves property slots empty.
- `tests/plan/decisions/test_character_row.py` — TBC target columns omit Classic honor fields, set TBC reset fields and leave other TBC-only columns to defaults.
- `tests/plan/test_plan.py` — a Classic → TBC build carries the Classic direction's dropped tables and not-transferred categories.

## Data and interfaces

- `NotTransferredCategory.tables` is renamed `note` (the report text after the label); constructor order stays `(label, note)`, in-repo callers pass positionally. The class remains exported from `plan`.
- `SourceCharacter.existing_tables` is optional; `None` means unknown (fixtures), a set names the source tables read.
- `validate` exports `SUPPORTED_PAIRS` from its package root for the direction-consistency test.
- No report format, CLI option, config key, exit code or persisted data changes.

## Migration and compatibility

No migration. TBC → Classic and hand-built fixtures are unchanged (`existing_tables=None` keeps the golden snapshot). Registering the direction also lets `apply` build a Classic → TBC plan; write verification remains story 03. TBC target defaults cover omitted columns.

## Risks

- **Extra schema query.** One source `information_schema` query per plan; accepted to tolerate missing tables.
- **Target defaults.** TBC-only columns rely on database defaults; story 03's apply verification covers the write.
- **Honor and rank.** Classic's honor columns have no TBC equivalent and are reported as not transferred; TBC honor/arena starts fresh.
- **Synthetic fixtures.** Unit tests use small row dicts; the live Classic → TBC `plan` run is the real-schema check.

## Test strategy

- `./check.sh`.
- Live `plan` with a Classic source / TBC target config: report names both expansions and the direction entries, exits 0, and leaves both databases unchanged; TBC → Classic plans are unchanged.
