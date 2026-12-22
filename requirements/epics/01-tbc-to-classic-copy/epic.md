# Epic 01: Copy one TBC character into Classic

## Outcome

One CMaNGOS admin can copy one eligible TBC character into a Classic character database, review exactly what will be kept, mapped, dropped and reset, apply the copy to the live Classic database after a backup, and log in to a playable Classic character. The source TBC character is unchanged.

## Scope

- One character, one direction: TBC → Classic.
- Eligible source: level 60 or lower, race and class available in Classic, source character offline, target server stopped, target account exists.
- Reads the source character, the target world database and the DBCs; never writes the source.
- Produces a plan and report of every row kept, mapped, dropped or reset before writing.
- Applies to the live Classic characters database after a backup, with new GUIDs.
- Refuses a target name that is already in use, naming the existing character; the tool deletes no character.
- Verifies the copied character's inventory, quests, spells, actions and homebind, and that the Classic server starts cleanly.
- Leaves the source TBC character untouched.

## Stories

- `01-configure-source-target` — An admin can describe the TBC source and Classic target and the tool validates the DB and DBC versions before reading or writing.
- `02-plan-character-copy` — An admin can select one TBC character and review an eligibility result plus a complete keep/map/drop/reset plan, with no writes.
- `03-apply-character-copy` — An admin can apply an approved plan to the live Classic characters DB after a backup, with new GUIDs.
- `04-code-readability` — A maintainer can follow one source row from the `SELECT` that reads it to the row `apply` inserts: the pipeline is documented, every row exposes named columns with typed access instead of a bare string map, and each keep, map, drop or reset rule lives in one module beside its tests.

## Dependencies

- Approved brief and roadmap.
- TBC source and Classic target server trees with their databases, world data and DBC files.
- MySQL or MariaDB credentials with read access to the source and write access to the target characters database.
- A downtime window with the source character offline and the target server stopped.
- Disk space for the target characters backup.
- Internal order: configure → plan → apply → readability.

## Done when

- An admin can configure a TBC source and Classic target; an unknown or mismatched DB/DBC version is refused before any read or write.
- One eligible TBC character produces a complete plan and report; ineligible characters are refused; plan mode writes nothing.
- An approved plan applies to the live Classic characters DB after a backup, with new GUIDs and no writes to the source.
- A target name collision is refused and names the existing character; the tool deletes no character.
- The copied character's kept items, quests and spells resolve against the target data, with no orphaned rows or source GUIDs.
- The copied character logs in on the Classic server, the server starts with `World initialized`, and the backup can roll the copy back before play.
- The real acceptance copy runs end to end from the documented commands, with every drop and reset in the report, and the source TBC character remains playable.
- `docs/architecture.md` walks one row from read to written row, every row exposes named typed columns, and changing a keep, map, drop or reset rule touches one module and its tests.
- The repository's check script passes without a running server.

## Not in scope

- Upward copies and the WotLK → TBC direction; those are later epics.
- Bulk, account, guild, mail or auction transfer.
- Moving or retiring the source character; this epic is copy-only.
- Inventing replacement items, spells or quests when the target has none.
- Automatic gear optimization or item substitution beyond an explicit alias.
- A GUI, daemon, scheduler or remote/cross-host orchestration.
- A built-in rollback command; the backup is the rollback path.
- Client-side data, CMaNGOS core changes, and schema versions other than the configured target.
