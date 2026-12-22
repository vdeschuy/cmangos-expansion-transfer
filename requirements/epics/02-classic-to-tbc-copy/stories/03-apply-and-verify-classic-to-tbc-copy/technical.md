# Technical analysis: Apply and verify the Classic to TBC copy

## Summary

`apply` is already direction-agnostic: it rebuilds the plan through `build_plan`, compares the rendered report byte for byte, probes the target realms, dumps the target characters database, allocates identifiers and writes in one transaction. With the Classic → TBC direction registered in story 02, it builds and applies that direction's plan too: the identifier columns cover every written table, the TBC target columns and `item_loot.suffix` have database defaults for omitted fields, and all written tables in the TBC characters schema are InnoDB.

No behaviour change is expected. The only production edit is `apply/copy.py` passing `build_plan` its arguments by keyword so tests can assert them by name; otherwise the work is direction-level unit coverage of the apply path and the live Classic → TBC acceptance copy, including verifying the copied TBC character and the backup. Any gap the live run exposes gets its own change.

## Current implementation

| Area | Files and symbols | Notes |
| --- | --- | --- |
| Apply sequence | `apply/copy.py::apply` | Reads the reviewed report, checks the backup path, opens clients, rebuilds with `plan/build.py::build_plan`, compares the rendered report, probes realms, checks InnoDB engines, dumps, allocates identifiers and writes; no direction branch. |
| Apply helpers | `apply/review_plan.py`, `probe_realm.py`, `backup_characters.py`, `target_identifiers.py`, `write.py` | Report comparison, realm refusal, dump, identifier tables and the transactional insert path are direction-agnostic; identifier columns cover every written table. |
| Direction | `plan/directions/classic_to_tbc.py`, `plan/directions/__init__.py` | Story 02 registers Classic → TBC, so `build_plan` already returns that direction's plan. |
| Tests | `tests/apply/test_apply.py` | The end-to-end `ApplyTest` fixture is TBC → Classic only; helper tests cover behaviour shared by both directions. |

## Proposed changes

### Tests and one keyword call

- No behaviour change. `apply/copy.py` passes `build_plan` its arguments by keyword (the only production edit); `apply/review_plan.py`, `probe_realm.py`, `backup_characters.py`, `target_identifiers.py` and `write.py` already handle both directions through `build_plan`, the shared row model and the direction-independent schema checks.
- `tests/apply/test_apply.py` — run the apply fixture for both TBC → Classic and Classic → TBC with keyword-only direction helpers and annotated class fields: cover config forwarding to `build_plan`, target-database selection, new identifiers and source-identifier absence, reviewed-report match/mismatch (including the other direction's report), summary, backup, realm refusal, engine check and identifier allocation. The existing TBC → Classic cases stay unchanged.
- `tests/test_cli.py` — cover the apply command output for both configs and apply exit codes 2 and 3.
- `tests/apply/test_review_plan.py`, `test_probe_realm.py`, `test_backup_characters.py`, `test_target_identifiers.py` and `test_write.py` already cover the shared helpers and need no direction-specific cases.
- If the first live Classic → TBC apply exposes a direction-specific failure, record it and make that production change with a regression test before continuing.

## Data and interfaces

No new or changed types, CLI arguments, config keys, report fields, exit codes or persisted formats. `apply` keeps epic 01 story 03's interface and consumes the `CharacterPlan` produced by story 02. The live acceptance uses a new report path, a new backup path and the existing TBC account for the named character.

## Migration and compatibility

No database, configuration or CLI migration. Existing TBC → Classic apply behaviour and tests are unchanged; story 02's registered direction already lets `apply` accept Classic → TBC. The live acceptance creates a target character and a backup, which the admin may restore or delete afterwards.

## Risks

- **First live write of the direction.** No production code changes are planned, so the first Classic → TBC apply is also the first real write test; mitigation: cover both directions in unit tests and take the pre-apply backup before the run. Any failure gets a targeted fix and a regression test.
- **TBC target defaults and engines.** Omitted TBC-only columns rely on schema defaults, and the write path refuses non-InnoDB written tables; the TBC base schema has both and `require_transactional_engines` checks the live target at run time.
- **Real target data.** The acceptance copy creates a TBC character and leaves a backup; use a test account/character and restore or remove them afterwards through the server's own tools.
- **Downtime.** `apply` refuses while a realm answers; the admin must stop the TBC server before the run, while the Classic source can stay online and playable.

## Test strategy

### Unit tests

- `tests/apply/test_apply.py` — run the apply fixture for both TBC → Classic and Classic → TBC, asserting `build_plan` receives the direction's config and that report match/mismatch, summary, backup, realm refusal, engine check and identifier allocation behave the same.
- Existing `test_review_plan.py`, `test_probe_realm.py`, `test_backup_characters.py`, `test_target_identifiers.py` and `test_write.py` cover the shared helpers unchanged.
- `./check.sh`.

### Integration checks

1. Stop the TBC target server; keep the Classic source running.
2. Create a fresh reviewed Classic → TBC plan for an eligible character and an existing TBC account: `plan --config config.classic-to-tbc.local.toml --character <classic> --account <tbc-account> --report <new plan>`.
3. Apply it with a new backup path: `apply --config config.classic-to-tbc.local.toml --character <classic> --account <tbc-account> --report <plan> --backup <new backup>`. Expect exit 0, the target character and identifier, the account, backup path and row count, and no file written after the backup.
4. Confirm the written TBC rows carry new identifiers and no source identifiers, kept/mapped/dropped/reset references match the report, and the Classic source, TBC world and TBC realmd databases are unchanged.
5. Start the TBC server, confirm `World initialized` and no database errors, log the copied character in and confirm it is playable with the losses and resets the report listed; confirm the Classic source character remains playable.
6. Load the backup to confirm the pre-run TBC characters database can be restored.
7. Re-run the TBC → Classic apply tests to confirm they are unchanged.
