# Technical analysis: Plan a WotLK to TBC copy

## Summary

Target column projection from epic 03 story 02 already omits WotLK-only columns and preserves TBC defaults; the WotLK → TBC direction is registered. The only new production rule is selecting the active action bar in `decide_actions`: WotLK `character_action.spec` can be 0 or 1, while TBC has no `spec` column and keys action rows by `(guid, button)`. Filter rows to `characters.activeSpec` and report the others as dropped.

## Current implementation

- `plan/decisions/actions.py::decide_actions` decides every row in `source.actions` without reading `spec` or `activeSpec`.
- `plan/decisions/__init__.py::_with_target_columns` already removes columns absent from the target table, so `character_action.spec`, WotLK-only `characters`/`character_queststatus`/`item_instance` columns are omitted when `build_plan` supplies the TBC column map.
- `plan/character.py::read_source_character` stores full raw `values` on each row; WotLK rows carry `characters.activeSpec` and `character_action.spec`, while TBC/Classic rows lack them.
- `plan/directions/wotlk_to_tbc.py` holds the WotLK → TBC dropped and not-transferred entries, including `WotLK systems`.

## Proposed changes

### Active action bar

- `src/cmangos_expansion_transfer/plan/decisions/actions.py` — read the active spec from `source.character.values.get("activeSpec")` (default 0) and each row's `spec` from `row.values.get("spec")`. Rows with a spec other than the active one become dropped `RowDecision`s with note `button <button>: action bar spec <spec> not carried`; other rows follow `_decide_action` unchanged. TBC/Classic rows have no `spec` field and are unaffected.
- No change to `plan/build.py`, `plan/decisions/__init__.py` or target projection.

### Tests

- `tests/plan/decisions/test_actions.py` — a WotLK character with `activeSpec = 1` and rows in specs 0 and 1 keeps only spec 1 rows and itemises spec 0 rows; a character without `activeSpec` defaults to spec 0; SQL `NULL` values are treated as absent, and an inactive-spec talent action row is dropped by the spec rule.
- `tests/plan/decisions/test_compose.py` — WotLK action rows projected to TBC action columns keep the active-spec row and omit `spec`.
- `tests/plan/test_plan.py` — a WotLK → TBC build carries the WotLK direction entries and passes the TBC target column map to `decide_character`.

## Data and interfaces

No new types, keys, options, exit codes or report format changes. `decide_actions` consumes raw `activeSpec`/`spec` values already present in `TableRow.values`; rows from non-active specs appear as dropped decisions with the report note.

## Migration and compatibility

No migration. TBC/Classic source rows lack `spec` and behave exactly as before; hand-built fixtures without `activeSpec` default to spec 0. WotLK-only columns and tables remain omitted/reported through story 02's target projection and direction data.

## Risks

- **Raw spec values.** `activeSpec` and `spec` are read from row raw values rather than typed fields; WotLK stores tinyint values, and missing values default safely. Tests pin the filtering and column omission.
- **Deferred live plan.** No live WotLK → TBC plan has run; synthetic tests and the base schema checks cover the rule, and the deferred live acceptance will confirm.

## Test strategy

- `./check.sh`; action tests for active/inactive specs and no-spec sources; compose projection test; direction/build tests; existing Classic/TBC and TBC → WotLK suites unchanged.
- Deferred live check: WotLK-source/TBC-target `plan` reports WotLK systems and produces TBC-shaped rows without database writes.
