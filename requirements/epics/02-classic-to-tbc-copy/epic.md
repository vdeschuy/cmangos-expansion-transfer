# Epic 02: Copy one Classic character into TBC

## Outcome

One CMaNGOS admin can copy one eligible Classic character into a TBC character database, review exactly what will be kept, mapped, dropped and reset, apply the copy to the live TBC database after a backup, and log in to a playable TBC character. The source Classic character is unchanged.

## Scope

- One character, one direction: Classic → TBC.
- Eligible source: level 70 or lower, race and class available in the TBC target data, source character offline, target server stopped, target account exists.
- Reads the source character, the target world database and the DBCs; never writes the source.
- Produces a plan and report of every row kept, mapped, dropped or reset before writing.
- Carries what the source has and lets the target structure decide the row shape: TBC-only content is never invented, and a target table or column the Classic source lacks gets no source data.
- Applies to the live TBC characters database after a backup, with new GUIDs.
- Refuses a target name that is already in use, naming the existing character; the tool deletes no character.
- Verifies the copied character's inventory, quests, spells, actions and homebind, and that the TBC server starts cleanly.
- Leaves the source Classic character untouched.

## Stories

- `01-enable-classic-to-tbc` — An admin can configure a Classic source and TBC target and the tool accepts the direction and validates the DB and DBC versions before reading or writing.
- `02-plan-classic-to-tbc-copy` — An admin can select one Classic character and review an eligibility result plus a complete keep/map/drop/reset plan, with no writes.
- `03-apply-and-verify-classic-to-tbc-copy` — An admin can apply an approved plan to the live TBC characters DB after a backup, with new GUIDs, and verify the TBC character while the source stays untouched.

## Dependencies

- Approved brief and roadmap.
- Epic 01: the plan/apply pipeline and its guarantees.
- Classic source and TBC target server trees with their databases, world data and DBC files.
- MySQL or MariaDB credentials with read access to the source and write access to the target characters database.
- A downtime window with the source character offline and the target server stopped.
- Disk space for the target characters backup.
- Internal order: enable → plan → apply and verify.

## Done when

- An admin can configure a Classic source and TBC target; an unknown or mismatched DB/DBC version is refused before any read or write.
- One eligible Classic character produces a complete plan and report; ineligible characters are refused; plan mode writes nothing.
- An approved plan applies to the live TBC characters DB after a backup, with new GUIDs and no writes to the source.
- A target name collision is refused and names the existing character; the tool deletes no character.
- The copied character's kept items, quests and spells resolve against the TBC target data, with no orphaned rows or source GUIDs.
- The copied character logs in on the TBC server, the server starts with `World initialized`, and the backup can roll the copy back before play.
- The real acceptance copy runs end to end from the documented commands, with every drop and reset in the report, and the source Classic character remains playable.
- Learned talents are dropped, position and hearth reset to the TBC starting location, and guild, group, mail, auction, account-level and server-state data are not transferred.
- The repository's check script passes without a running server.

## Not in scope

- The remaining directions: TBC → WotLK and WotLK → TBC are later epics; TBC → Classic already exists.
- Bulk, account, guild, mail or auction transfer.
- Moving or retiring the source character; this epic is copy-only.
- Inventing replacement items, spells or quests, or granting content that only exists in TBC.
- Automatic gear optimization or item substitution beyond an explicit alias.
- A GUI, daemon, scheduler or remote/cross-host orchestration.
- A built-in rollback command; the backup is the rollback path.
- Preserving the source position, zone or hearth even though TBC has the maps; every copy lands at its race and class starting location for now.
- Client-side data, CMaNGOS core changes, and schema versions other than the configured target.
