# Functional analysis: Apply and verify the WotLK to TBC copy

## Context

Epic 01's `apply` contract and story 02's WotLK → TBC plan (including active-spec filtering and target-shaped rows) already exist. This story adds WotLK → TBC coverage of the apply contract; the live apply and TBC character verification are deferred by the user and will be recorded when run.

## Users and actors

- **Admin:** applies a reviewed WotLK → TBC plan to the stopped TBC stack.
- **WotLK source character:** named in the report, offline and read-only.
- **TBC target stack:** characters database receives the write after a backup; world and realmd are read only.
- **Maintainer:** keeps the apply path tested for every supported direction.

## Current behaviour

`apply` rebuilds the plan through the shared pipeline and accepts WotLK → TBC with story 02's active-spec and target-shaped rows, but the end-to-end apply fixture and CLI tests do not cover this direction. No live WotLK → TBC apply has been run.

## Desired behaviour

`apply` keeps epic 01 story 03's contract for WotLK → TBC: same arguments, stack validation, byte-for-byte reviewed-report check, realm refusal, target characters backup, new identifiers, one transaction, summary, exit codes and no character replacement. The rebuilt plan uses the WotLK → TBC direction and target-shaped rows, including only the active action bar; a changed report or data refuses the run with no writes.

The live acceptance will be covered later: apply a reviewed WotLK → TBC plan to the stopped TBC stack, verify the copied character logs in and is playable, and confirm the source and other target databases are unchanged.

## Requirements

1. `apply` supports WotLK → TBC with epic 01 story 03's arguments, guarantees, summary and exit codes unchanged.
2. The rebuilt plan uses the WotLK → TBC direction and target-shaped active-spec rows; changed data/report stops with no writes.
3. Written rows use new character, item and pet identifiers, follow the plan's decisions and carry no source identifiers.
4. Unit coverage exercises the apply and CLI paths for WotLK → TBC and keeps existing directions unchanged.
5. The live apply, login and backup verification are deferred and recorded when run.

## Out of scope

- Running the live apply now (deferred by the user).
- Changing the apply contract, arguments, write mechanics or exit codes.
- Other directions, bulk transfer, account/guild/mail transfer, rollback command, server management, client-side data, core changes, GUI or non-Linux platforms.

## Acceptance checks

- [ ] The end-to-end apply fixture runs for WotLK → TBC, covering report match/mismatch, transaction write, summary, backup, realm refusal, engine check and identifier allocation.
- [ ] The rebuilt plan is passed the configured WotLK → TBC stacks and writes only to the target characters database with no source identifiers in the SQL.
- [ ] The CLI apply output is checked for a WotLK → TBC config, and existing direction tests are unchanged.
- [ ] Live WotLK → TBC acceptance is recorded when run (deferred).
