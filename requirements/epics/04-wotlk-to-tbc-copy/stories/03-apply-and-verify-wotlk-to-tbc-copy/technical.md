# Technical analysis: Apply and verify the WotLK to TBC copy

## Summary

`apply` is direction-agnostic and story 02 already shapes WotLK → TBC rows and filters action bars. No production change is expected; add WotLK → TBC to the apply fixture and CLI apply test, with the live acceptance deferred.

## Current implementation

- `apply/copy.py::apply` rebuilds through `build_plan`, compares the rendered report, probes target realms, backs up the target characters database, allocates identifiers and writes one transaction; it has no direction branch.
- `tests/apply/test_apply.py` covers TBC → Classic, Classic → TBC and TBC → WotLK; it does not yet cover WotLK → TBC.
- `tests/test_cli.py` loops three configs in the apply success test; WotLK → TBC is absent.

## Proposed changes

- `tests/apply/test_apply.py` — add `WotlkToTbcApplyTest(ApplyTest)` with `source_expansion = Expansion.WOTLK` and `target_expansion = Expansion.TBC`.
- `tests/test_cli.py` — add `("wotlk", "tbc")` to the apply config loop.
- No production files change.

## Data and interfaces

No new types, CLI arguments, config keys, report fields, exit codes or persisted formats. `apply` consumes story 02's WotLK → TBC `CharacterPlan`.

## Migration and compatibility

No migration. Existing apply direction tests are unchanged. The live WotLK → TBC apply is deferred with the user's approval waiver and will be recorded when run.

## Risks

- **Deferred live write.** The real TBC target write and character login are not verified by this story; story 02's plan tests and shared apply tests cover the logic, and live acceptance will check the real target later.
- **Target defaults.** TBC-only columns omitted from WotLK source rows rely on TBC defaults; the base schemas were checked and live apply will confirm.

## Test strategy

- `./check.sh`; the apply fixture runs for WotLK → TBC and the CLI apply output covers the config.
- Live acceptance deferred: reviewed WotLK → TBC plan, stopped TBC target, apply with backup, target data/identifier checks, server startup and character login, source and other databases unchanged.
