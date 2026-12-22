# Technical analysis: Apply and verify the TBC to WotLK copy

## Summary

`apply` is direction-agnostic: it rebuilds the plan through `build_plan`, compares the rendered report, probes realms, backs up the target characters database, allocates identifiers and writes in one transaction. Story 02 made the rebuilt rows WotLK-shaped, and the TBC → WotLK direction is registered. No production change is expected; add TBC → WotLK coverage to the apply fixture and the CLI apply test, with the live acceptance deferred.

## Current implementation

- `apply/copy.py::apply` calls `build_plan`, compares `render_report` bytes, probes target realms, checks InnoDB engines, dumps the target characters database, allocates identifiers and writes one transaction; it has no direction branch.
- `apply/write.py`, `target_identifiers.py`, `review_plan.py`, `probe_realm.py` and `backup_characters.py` are shared by all directions.
- `tests/apply/test_apply.py` has `ApplyTest` (TBC → Classic) and `ClassicToTbcApplyTest`; `tests/test_cli.py` loops the two older configs in its apply success test.
- Story 02's plan column projection shapes rows for the WotLK target; `build_plan` is mocked in the apply fixture, so the apply tests only need a matching TBC → WotLK config and plan.

## Proposed changes

- `tests/apply/test_apply.py` — add `TbcToWotlkApplyTest(ApplyTest)` with `source_expansion = Expansion.TBC` and `target_expansion = Expansion.WOTLK`; all inherited apply cases run for the direction, including target database and source identifier checks.
- `tests/test_cli.py` — add `("tbc", "wotlk")` to the apply command's config loop.
- No production files change.

## Data and interfaces

No new types, CLI arguments, config keys, report fields, exit codes or persisted formats. `apply` consumes story 02's WotLK-shaped `CharacterPlan`.

## Migration and compatibility

No migration. Existing TBC → Classic and Classic → TBC apply tests are unchanged. The live TBC → WotLK apply is deferred with the user's approval waiver and will be recorded when run.

## Risks

- **Deferred live write.** The WotLK target write and character login are not verified by this story; story 02's plan tests and the shared apply tests cover the logic, and the live acceptance will check the real target later.
- **Target-schema defaults.** Omitted target-only WotLK columns rely on database defaults; the schema base files were checked and the live apply will confirm them.

## Test strategy

- `./check.sh`; the apply fixture now runs for TBC → WotLK, and CLI apply output covers the config.
- Live acceptance deferred: reviewed TBC → WotLK plan, stopped WotLK target, apply with backup, target data/identifier checks, server startup and character login, source and other databases unchanged.
