# Technical analysis: Enable the TBC to WotLK direction

## Summary

Validation already branches on each stack's expansion; only `SUPPORTED_PAIRS` in `validate/command.py` limits the pair. Add `(TBC, WOTLK)` there, add the TBC → WotLK direction module and registry entry so the pair list and direction list stay coupled, and cover them in tests. No other production change.

## Current implementation

| Area | Files and symbols | Notes |
| --- | --- | --- |
| Pair gate | `validate/command.py::SUPPORTED_PAIRS`, `require_supported_transfer` | Accepts `(TBC, CLASSIC)` and `(CLASSIC, TBC)`; every other pair raises `ValidationError` before clients open. |
| Per-expansion checks | `validate/schema.py::determine_version_expectations`, `dbc.py::require_dbc_set` | Already select rules by `stack.expansion` for all three expansions, including WotLK's `WoTLKDB` prefix and DBC set. |
| Tests | `tests/validate/test_validate.py` | Treats `(TBC, WOTLK)` as unsupported; has source-order cases for the two older pairs. |

## Proposed changes

- `validate/command.py` — add `(TBC, WOTLK)` to `SUPPORTED_PAIRS`; no other validation change.
- New `plan/directions/tbc_to_wotlk.py` — `DROPPED_TABLES` (corpse, character_battleground_data, character_instance, character_social, pvpstats_players, character_stats), `NOT_TRANSFERRED` (Guild and arena, Group, Mail and auction, Account-level, Talents, Pet loyalty and training, Server state) and `DIRECTION` for TBC → WOTLK.
- `plan/directions/__init__.py` — register the direction in `DIRECTIONS`.
- `tests/validate/test_validate.py` — add a TBC → WotLK pair-pass case and a validate test asserting source-then-target order; move TBC → WotLK out of the unsupported loop so it covers the remaining pairs.
- `tests/plan/test_directions.py` — add the TBC → WotLK reason and category assertions; the all-pairs consistency test keeps `SUPPORTED_PAIRS` and directions in step.
- Existing schema, DBC, config and CLI tests cover the expansion-specific rules. No change to `config.py`, `validate/schema.py`, `dbc.py`, `cli.py`, `config.example.toml` or `README.md`.

## Data and interfaces

No new types, keys, options, exit codes or messages. `validate` starts accepting `source=tbc`, `target=wotlk`. The direction is registered in this story, so `direction_for(TBC, WOTLK)` succeeds too; TBC → WotLK planning and apply behavior is completed and tested in stories 02 and 03.

## Migration and compatibility

No migration; validation stays read-only and existing directions are unchanged. The pair gate and direction registry are coupled by the existing all-pairs test.

## Risks

- **Planning before story 02:** because the pair and direction are registered here, TBC → WotLK `plan` and `apply` can reach the existing pipeline before the WotLK target-column handling and tests of stories 02 and 03; accepted as an intermediate state and covered by those stories.

## Test strategy

- `tests/validate/test_validate.py` additions above; existing schema/DBC/config/CLI tests cover TBC/WotLK rules.
- Live: `validate` with a TBC-source/WotLK-target config prints both stacks and `Validation OK!`; a wrong target DBC folder or stale schema names the stack/file and exits 3.
- `./check.sh`.
