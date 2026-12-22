# Functional analysis: Apply and verify the TBC to WotLK copy

## Context

Epic 01's `apply` contract and story 02's target-shaped TBC → WotLK plan already exist. This story adds TBC → WotLK coverage of the apply contract; the live apply and WotLK character verification are deferred by the user and will be recorded when run.

## Users and actors

- **Admin:** applies a reviewed TBC → WotLK plan to the stopped WotLK stack.
- **TBC source character:** named in the report, offline and read-only.
- **WotLK target stack:** characters database receives the write after a backup; world and realmd are read only.
- **Maintainer:** keeps the apply path tested for each supported direction.

## Current behaviour

`apply` rebuilds the plan through the shared pipeline and already accepts TBC → WotLK with story 02's target-shaped rows, but the end-to-end apply fixture and CLI tests do not cover this direction. No live TBC → WotLK apply has been run.

## Desired behaviour

`apply` keeps epic 01 story 03's contract for TBC → WotLK: same arguments, stack validation, byte-for-byte reviewed-report check, realm refusal, target characters backup, new identifiers, one transaction, summary, exit codes and no character replacement. The rebuilt plan carries the TBC → WotLK direction and WotLK-shaped rows; a changed report or data refuses the run with no writes; the target database is the WotLK characters database.

The live acceptance will be covered later: apply a reviewed TBC → WotLK plan to the stopped WotLK stack, verify the copied character logs in and is playable, and confirm the source and other target databases are unchanged.

## Requirements

1. `apply` supports TBC → WotLK with epic 01 story 03's arguments, guarantees, summary and exit codes unchanged.
2. The rebuilt plan uses the TBC → WotLK direction and target-shaped rows; changed source, target or report data stops with no writes.
3. Written rows use new character, item and pet identifiers, follow the plan's kept/mapped/dropped/reset values and carry no source identifiers.
4. Unit coverage exercises the apply and CLI paths for TBC → WotLK and keeps existing directions unchanged.
5. The live apply, login and backup verification are deferred and recorded when run.

## Out of scope

- Running the live apply now (deferred by the user).
- Changing the apply contract, arguments, write mechanics or exit codes.
- Other directions, bulk transfer, account/guild/mail transfer, rollback command, server management, client-side data, core changes, GUI or non-Linux platforms.

## Acceptance checks

- [ ] The end-to-end apply fixture runs for TBC → WotLK, covering report match/mismatch, transaction write, summary, backup, realm refusal, engine check and identifier allocation.
- [ ] The rebuilt plan is passed the configured TBC → WotLK stacks and writes only to the target characters database with no source identifiers in the SQL.
- [ ] The CLI apply output is checked for a TBC → WotLK config, and existing direction tests are unchanged.
- [ ] Live TBC → WotLK acceptance is recorded when run (deferred).
