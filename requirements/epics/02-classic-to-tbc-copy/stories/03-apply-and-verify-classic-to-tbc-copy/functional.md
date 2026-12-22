# Functional analysis: Apply and verify the Classic to TBC copy

## Context

Story 02 produces a reviewed Classic → TBC plan and writes nothing. Epic 01's `apply` already rebuilds and compares a reviewed plan, refuses while a target realm answers, backs up the target characters database, allocates new identifiers and writes in one transaction for TBC → Classic. This story makes those guarantees hold for Classic → TBC and covers the live apply and verification of the copied TBC character; the Classic source stays untouched and playable.

## Users and actors

- **Admin (primary):** applies a reviewed Classic → TBC plan to the stopped TBC stack, then verifies the copied TBC character is playable; needs the write to match the report and the backup to allow rollback before play.
- **Classic source character:** named in the report, offline and read-only; reread to prove the plan has not moved.
- **TBC target stack:** configured TBC databases, stopped during `apply`; the characters database receives the write after a backup, while world and realmd are read only.
- **Maintainer:** keeps the apply path testable without a running server when schemas or write rules change.

## Current behaviour

`apply` already carries the TBC → Classic guarantees from epic 01. Since story 02 registered the Classic → TBC direction, it also rebuilds a Classic → TBC plan and runs the same generic write path. No test or live run has yet applied a Classic → TBC plan or verified the copied TBC character.

## Desired behaviour

`apply` keeps epic 01 story 03's contract unchanged for Classic → TBC: same arguments, stack validation, byte-for-byte reviewed-report check, realm refusal, target characters backup, new identifiers, one transaction, summary, exit codes and no character replacement.

For this direction the admin can:

- apply a reviewed Classic → TBC plan to the stopped TBC stack; the rebuilt plan carries the Classic → TBC direction entries, and changed source, target or report data refuses the run with no writes;
- rely on the write using new character, item and pet identifiers, following the report's kept, mapped, dropped and reset values and leaving no source identifier in the target;
- restore the pre-run TBC characters database from the backup and confirm the Classic source, TBC world and TBC realmd were not written;
- log the copied TBC character in, see the TBC server start with `World initialized` and no database errors, and find the character playable with the losses and resets the report listed.

## Requirements

1. `apply` supports Classic → TBC with epic 01 story 03's arguments, guarantees, summary and exit codes unchanged.
2. The rebuilt plan uses the Classic → TBC direction entries; a source, target or reviewed-report change stops the run with no writes.
3. The written TBC character and its items, pets, inventory and other rows use new identifiers, follow the report's kept, mapped, dropped and reset decisions, and carry no source character, item or pet identifier.
4. The backup captures the whole target characters database and restores the pre-run state; the Classic source, TBC world and TBC realmd are never written.
5. Unit coverage exercises the apply, plan-comparison, identifier and write paths for Classic → TBC and keeps the TBC → Classic guarantees unchanged.
6. The live acceptance copy applies a reviewed Classic → TBC plan to the stopped TBC stack, the server starts with `World initialized` and no database errors, the copied character logs in and is playable with the reported losses and resets, the backup restores the pre-run state, and the Classic source character remains untouched and playable.

## Out of scope

- Changing epic 01 story 03's `apply` contract, arguments, file checks, realm probe, write mechanics or exit codes; any change the live run needs gets its own agreement.
- A built-in rollback command or automatic restore; the backup is loaded by the admin.
- Stopping, starting or watching servers; creating, deleting or renaming accounts or characters; replacing an existing character name.
- Bulk or multi-character runs, accounts/guilds/mail/auctions/realms as first-class objects, automatic gear optimisation, and inventing content the plan dropped.
- Backups of the Classic source or TBC world/realmd, and backup retention.
- Other directions, client-side data, CMaNGOS core changes, GUI/daemon/remote orchestration, and Windows/macOS.

## Acceptance checks

- [ ] With a valid config, a reviewed Classic → TBC report, a stopped TBC stack and a free backup path, `apply` exits 0, prints the target character and new identifier, the account, the backup path and the row count, and the character exists on the named TBC account; no file is written after the backup.
- [ ] A report changed by one byte, or data changed since planning, makes `apply` exit 3, name the report and write nothing; both databases keep their rows.
- [ ] An unknown character or account, an online or ineligible source, or a taken target name stops the run like `plan`; applying the same report twice is refused; nothing is written.
- [ ] A running TBC realm refuses the run naming its realm and port; a stopped server lets it succeed. An existing backup path or a missing backup directory exits 2; a failed dump exits 3, leaves no partial file and writes nothing.
- [ ] Written rows carry new character, item and pet identifiers and no source identifier; kept, mapped, dropped and reset references match the report.
- [ ] A failed write leaves the target characters database in its pre-run state; loading the backup into an empty database recreates every row of the target characters database.
- [ ] After success the Classic source database has the same rows as before and the TBC world and realmd databases are unchanged; `apply` succeeds while the Classic server runs and the source character remains playable.
- [ ] The live acceptance copy logs in on the TBC server, the server starts with `World initialized` and no database errors, and the character is playable with the losses and resets the report listed; the Classic source character remains playable.
