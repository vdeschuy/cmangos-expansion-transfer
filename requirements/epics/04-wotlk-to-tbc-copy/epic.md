# Epic 04: Copy one WotLK character into TBC

## Outcome

One CMaNGOS admin can copy one eligible WotLK character back into a TBC characters database with the same reviewed plan, verified playable result and reversible backup guarantees as the earlier epics; the source WotLK character stays unchanged.

## Scope

- One character, one direction: WotLK → TBC.
- Reuses epic 01/02/03's `validate`, `plan` and `apply` contracts, report format and exit codes.
- Eligibility uses the TBC cap (70), TBC race/class data (so a death knight is refused), the target realmd and characters databases, an offline source, a stopped target, an existing target account and a free target name.
- Carries what the WotLK source has and lets the TBC target decide its structure: WotLK-only columns and tables are omitted and reported; the TBC-only pet loyalty/training and `itemTextId` columns use TBC defaults; no WotLK-only content is invented.
- Action bars: WotLK spec rows are reduced to the active spec (`characters.activeSpec`); rows from another spec are dropped and itemised so the single TBC action bar has no duplicate buttons.
- Learned talents dropped; position, zone and hearth reset to the TBC start location; guild, group, mail/auction, account-level and server-state data not transferred.
- Verifies the copied TBC character logs in and is playable; the TBC server starts with `World initialized` and no database errors; the backup restores the pre-run target state.

## Stories

- `01-enable-wotlk-to-tbc` — validation accepts the WotLK → TBC pair and registers its direction policy.
- `02-plan-wotlk-to-tbc-copy` — planning produces the complete WotLK → TBC report with target-shaped rows and active-spec actions.
- `03-apply-and-verify-wotlk-to-tbc-copy` — applying uses the shared tests and the live acceptance verifies the TBC character.

## Dependencies

- Approved brief and roadmap; epics 01, 02 and 03.
- WotLK source and TBC target server trees, databases, world data and DBC files; database credentials and downtime.

## Done when

- `validate`, `plan` and `apply` accept the WotLK → TBC pair with the established guarantees.
- A WotLK character plans against the TBC target schema; WotLK-only columns/tables are omitted and reported, action rows use only the active spec, and no WotLK-only content is invented.
- A reviewed plan applies to the live TBC characters database after a backup with new identifiers and no source writes; the backup restores the pre-run state.
- The copied character logs in on the TBC server, the server starts with `World initialized` and no database errors, and the character is playable with the losses and resets the report listed.
- The source WotLK character remains untouched and playable, and the repository check script passes.

## Not in scope

- Other directions, bulk or account transfer, a built-in rollback command, server management, client-side data and CMaNGOS core changes.
- A GUI, daemon, scheduler, remote orchestration, Windows or macOS.
- Inventing WotLK-only content or abilities the TBC target cannot have.
