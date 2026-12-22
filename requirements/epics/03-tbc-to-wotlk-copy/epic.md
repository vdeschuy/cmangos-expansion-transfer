# Epic 03: Copy one TBC character into WotLK

## Outcome

One CMaNGOS admin can copy one eligible TBC character into a WotLK characters database with the same reviewed plan, verified playable result and reversible backup guarantees as epic 02; the source TBC character stays unchanged.

## Scope

- One character, one direction: TBC → WotLK.
- Reuses epic 01 and 02's `validate`, `plan` and `apply` contracts, report format and exit codes.
- Eligibility uses the WotLK cap (80), WotLK race and class data, the target realmd and characters databases, an offline source, a stopped target, an existing target account and a free target name.
- Carries what the TBC source has and lets the WotLK target decide its structure: TBC-only fields the WotLK schema dropped (pet loyalty/training, item text) are reported as not transferred, and WotLK-only content is not invented.
- Learned talents dropped; position, zone and hearth reset to the WotLK start location; guild, group, mail/auction, account-level and server-state data not transferred.
- Verifies the copied WotLK character logs in and is playable; the WotLK server starts with `World initialized` and no database errors; the backup restores the pre-run target state.

## Stories

- `01-enable-tbc-to-wotlk` — validation accepts the TBC → WotLK pair.
- `02-plan-tbc-to-wotlk-copy` — planning produces the complete TBC → WotLK report with target-shaped rows.
- `03-apply-and-verify-tbc-to-wotlk-copy` — applying writes the reviewed TBC → WotLK plan after a backup, and the live acceptance verifies the WotLK character.

## Dependencies

- Approved brief and roadmap; epics 01 and 02.
- TBC source and WotLK target server trees, databases, world data and DBC files.
- Database credentials with read access to the source and write access to the target characters database.
- Downtime with the source character offline and the target server stopped, plus disk space for the target characters backup.

## Done when

- `validate`, `plan` and `apply` accept the TBC → WotLK pair with the established guarantees.
- A TBC character plans without error against the WotLK target schema; target-absent TBC fields are omitted from written rows and reported as not transferred, and WotLK-only content is not invented.
- A reviewed TBC → WotLK plan applies to the live WotLK characters database after a backup with new identifiers and no source writes; the backup restores the pre-run state.
- The copied character logs in on the WotLK server, the server starts with `World initialized` and no database errors, and the character is playable with the losses and resets the report listed.
- The source TBC character remains untouched and playable, and the repository check script passes.

## Not in scope

- Other directions (WotLK → TBC is epic 04), bulk or account transfer, a built-in rollback command, server management, client-side data and CMaNGOS core changes.
- A GUI, daemon, scheduler, remote orchestration, Windows or macOS.
- Inventing WotLK-only content or abilities the TBC source does not have.
