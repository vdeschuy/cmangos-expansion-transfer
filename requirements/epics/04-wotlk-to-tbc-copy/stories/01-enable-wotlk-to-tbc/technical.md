# Technical analysis: Enable the WotLK to TBC direction

## Summary

Validation already branches on each stack's expansion; only `SUPPORTED_PAIRS` in `validate/command.py` limits the pair. Add `(WOTLK, TBC)` there, add the WotLK → TBC direction module and registry entry, and cover them in tests. No other production change.

## Current implementation

| Area | Files and symbols | Notes |
| --- | --- | --- |
| Pair gate | `validate/command.py::SUPPORTED_PAIRS`, `require_supported_transfer` | Accepts the three earlier pairs; every other pair raises `ValidationError` before clients open. |
| Per-expansion checks | `validate/schema.py::determine_version_expectations`, `dbc.py::require_dbc_set` | Already select rules by `stack.expansion` for all three expansions. |
| Tests | `tests/validate/test_validate.py` | Treats `(WOTLK, TBC)` as unsupported. |

## Proposed changes

- `validate/command.py` — add `(WOTLK, TBC)` to `SUPPORTED_PAIRS`.
- New `plan/directions/wotlk_to_tbc.py` — `DROPPED_TABLES` (corpse, character_battleground_data, character_instance, character_social, pvpstats_players, character_stats), `NOT_TRANSFERRED` (Guild and arena, Group, Mail and auction, Account-level, Talents, WotLK systems, Server state) and `DIRECTION` for WOTLK → TBC.
- `plan/directions/__init__.py` — register the direction in `DIRECTIONS`.
- `tests/validate/test_validate.py` — add WotLK → TBC pass and stack-order cases; remove WotLK → TBC from the unsupported loop.
- `tests/plan/test_directions.py` — add the WotLK → TBC reason and category assertions; the all-pairs consistency test keeps the pair and direction lists in step.
- No change to config, schema, DBC, CLI or plan/apply code.

## Data and interfaces

No new types, keys, options, exit codes or messages. `validate` accepts `source=wotlk`, `target=tbc`; the direction is registered so `direction_for(WOTLK, TBC)` succeeds; planning/apply testing follows in stories 02 and 03.

## Migration and compatibility

No migration; validation remains read-only and existing directions are unchanged. The pair gate and direction registry are coupled by the existing all-pairs test.

## Risks

- **Planning before story 02:** the registered pair can reach the existing plan pipeline before the active-spec action rule and tests of story 02; accepted as an intermediate state and covered by story 02.

## Test strategy

- `tests/validate/test_validate.py` and `tests/plan/test_directions.py` additions above; existing schema/DBC/config/CLI tests cover the expansion rules.
- Live: `validate` with a WotLK-source/TBC-target config prints both stacks and `Validation OK!`; a mismatched schema or DBC signature names the stack/file and exits 3.
- `./check.sh`.
