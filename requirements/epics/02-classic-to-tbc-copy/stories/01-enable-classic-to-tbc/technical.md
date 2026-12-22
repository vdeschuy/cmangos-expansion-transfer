# Technical analysis: Enable the Classic to TBC direction

## Summary

Validation already branches on each stack's expansion: config parsing, schema prefixes, required DBC files and race/class sentinels all handle Classic and TBC. Only `SUPPORTED_PAIRS` in `validate/command.py` limits the pair. Add `(CLASSIC, TBC)` there and update its tests; no other production change.

## Current implementation

| Area | Files and symbols | Notes |
| --- | --- | --- |
| Pair gate | `validate/command.py::SUPPORTED_PAIRS`, `require_supported_transfer` | Accepts only `(TBC, CLASSIC)`; every other pair raises `ValidationError` before clients open. |
| Per-expansion checks | `validate/schema.py::determine_version_expectations`, `dbc.py::require_dbc_set` | Select rules by `stack.expansion` for all three expansions. |
| Tests | `tests/validate/test_validate.py` | Treats `(CLASSIC, TBC)` as unsupported and has no Classic-source validate-order case. |

## Proposed changes

- `validate/command.py` — add `(CLASSIC, TBC)` to `SUPPORTED_PAIRS`; no other production change.
- `tests/validate/test_validate.py` — add a Classic → TBC pair-pass case and a validate test asserting source-then-target order; move Classic → TBC out of the unsupported loop so it covers the remaining seven pairs.
- Existing schema, DBC, config and CLI tests already cover the expansion-specific rules. No change to `config.py`, `validate/schema.py`, `dbc.py`, `cli.py`, `config.example.toml` or `README.md`.

## Data and interfaces

No new types, keys, options, exit codes or messages. `validate` starts accepting `source=classic`, `target=tbc`. Because `plan` shares `require_valid_config`, Classic → TBC `plan`/`apply` pass the gate and fail at `direction_for` (exit 2, no writes) until story 02 registers the direction.

## Migration and compatibility

No migration; validation stays read-only and TBC → Classic is unchanged. The pair gate and direction registry are coupled by a test added in story 02.

## Risks

- **Pair-list drift:** validation and the direction registry are separate lists; story 02 adds a test coupling them.
- **Intermediate plan/apply error:** the new pair reaches `direction_for` before story 02; accepted for one story and writes nothing.

## Test strategy

- `tests/validate/test_validate.py` additions above; existing schema/DBC/config/CLI tests cover Classic/TBC rules.
- Live: `validate` with a Classic-source/TBC-target config prints both stacks and `Validation OK!`; a wrong target DBC folder or stale schema names the stack/file and exits 3.
- `./check.sh`.
