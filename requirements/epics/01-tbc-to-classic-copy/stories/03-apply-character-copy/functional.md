# Functional analysis: Apply one character copy

## Context

Story 02 produces a reviewable plan and report, then stops: the plan proves that a TBC character may be copied, that every kept row reaches a target the Classic stack knows, and what is lost, but it writes nothing. To finish the job the admin must execute that plan against the live Classic characters database, without taking any decision the report did not already show, and with a way back if the result is wrong.

This story adds an `apply` command. It re-derives the plan with the same rules, proves the result is the plan the admin reviewed, takes a backup of the target characters database, writes the character under fresh identifiers, and prints what it created.

## Users and actors

- **Admin (primary):** has reviewed a plan report and reruns the command with it to write the copy, or is told why the copy is refused. Needs the write to stop on anything the report did not cover, and needs the backup to undo the copy before the character is played.
- **TBC source character:** the one character named in the reviewed report, still offline and read-only. Its rows are read once more to prove the plan has not moved and to build the target rows.
- **Classic target stack:** the configured target databases, stopped for the duration. Its characters database receives the copy; its world database and realm database are only read to confirm the account and the referenced records still resolve.
- **Maintainer:** extends the mapping rules and the row-writing code when CMaNGOS schemas change; needs the write path to be testable without a running server.

## Current behaviour

Today the tool stops at the review. `validate` proves that the two stacks are the ones configured, `plan` proves that one character may be copied and writes the report, and neither command writes to either database. Nothing in the tool can insert a character, choose new identifiers for it, or take back an insertion.

## Desired behaviour

The admin runs one command with the config, the source character name, the target account, the reviewed report path and a backup path. It first applies the same stack validation as `validate`, then rebuilds the plan from the current source and target data, with the same rules and the same eligibility checks. If any check now fails — the character came online, the account is gone, the target name was taken — the run stops with the message and exit code `plan` would give.

The rebuilt plan is rendered as a report and compared, byte for byte, with the reviewed file. If the two differ, the run writes nothing and stops, naming the file and saying that the reviewed plan no longer matches the data; the admin plans again and reviews the new report. A missing or unreadable reviewed file is a usage error. A target name that is already taken stops the run when the plan is rebuilt, naming the existing character; applying the same report twice is refused, because the second run's plan describes the character the first run created.

Before any write, the command reads the realms in the target realmd and tries to connect to each realm's world port. If one answers, the run stops and names the realm and port, because that server is still running. A realm that refuses the connection or does not answer within a short timeout is stopped. An address that cannot be resolved stops the run as a config error.

The command then dumps the whole target characters database to the backup path, every table, and stops if the dump fails or the file already exists. Only a complete dump is followed by a write.

The write creates the character on the target account under a new character identifier, with the column values the plan keeps and resets. Its child rows get the new character identifier; item instances and pets get new identifiers of their own. Every reference follows the reviewed plan exactly: a kept record keeps its identifier, a mapped row uses the target identifier, a dropped row is not written, and a reset row uses the value the report names. All writes share one database transaction, so a failure at any point leaves the characters database as it was, with no partial character.

After the write the command prints the target character and identifier, the target account, the backup path and the number of rows written, and writes no file after the backup. Applying the same report twice is refused when the plan is rebuilt, because the target name is now taken.

The source database is only read. The source character, the target world database and the target realmd are not written.

## Requirements

1. The tool provides an `apply` command with a required config path, source character name, target account name, reviewed report path and backup path.
2. `apply` applies the same stack validation as `validate` before reading any character row, and stops with the same error and exit-code behaviour.
3. `apply` rebuilds the plan with the same rules and eligibility checks as `plan`. A check that now fails stops the run with the message and exit code `plan` would give, and nothing is written.
4. The rebuilt plan, rendered as a report, must equal the reviewed file byte for byte. Any difference stops the run, names the file and exit 3, and writes nothing.
5. A reviewed report path that does not exist or cannot be read stops the run, names the path and exits 2.
6. A backup path that already exists stops the run, names the path and exits 2. It is never overwritten.
7. `apply` stops before any write when a realm in the target realmd answers on its world port, naming the realm name and port. A realm that refuses the connection or times out within a short wait counts as stopped.
8. A realm address that cannot be resolved stops the run, names the realm, and exits 2.
9. Before the first target write, `apply` dumps every table of the target characters database to the backup path. A backup directory that does not exist stops the run and exits 2; a dump that starts and then fails stops the run, names the backup path and exits 3. Nothing is written in either case.
10. `apply` creates the character under a new character identifier on the target account, with the column values the plan keeps and the reset values it names.
11. Every child row is written under the new character identifier; item instances and pets receive new identifiers of their own. Kept references keep their identifier, mapped references use the target identifier, dropped rows are not written and reset rows use the named fallback, so no source character or item identifier survives in the written rows.
12. All target writes form one transaction. A failure at any point leaves the characters database as it was, with no partial character.
13. A successful run prints the target character and identifier, the target account, the backup path, and the number of rows written. It writes no file after the backup.
14. `apply` never writes the source database, the target world database or the target realmd.
15. Exit 0 for a completed copy, 2 for config or usage errors, 3 for validation, eligibility, plan-mismatch or dump failures; the first problem is reported.

## Out of scope

- Verifying the copied character in game, booting the Classic server, or confirming `World initialized`; that is story 04.
- Restoring the backup or undoing a completed copy; the backup is the rollback path, run by the admin, and there is no built-in rollback command.
- Stopping, starting or watching either server; the admin owns the downtime window around the run.
- Creating, renaming or deleting the target account.
- Replacing or merging into a character that already holds the target name; the admin removes it with the server's own character deletion before copying.
- Copying anything the plan reports as dropped, reset or not transferred beyond what requirement 11 states; the report records the loss and nothing is repaired.
- Hand-editing the reviewed report, or any way to apply decisions the rebuild did not produce.
- Backups of the source database, the target world database or the target realmd; only the target characters database is backed up.
- Deleting, retiring or editing the source character, or preventing the admin from doing so afterwards.
- Deleting old backups, or keeping a retention policy.
- Bulk or multi-character runs, and accounts, guilds, mail, auctions or realms as first-class objects.
- Directions other than TBC to Classic, and schema versions other than the configured target.
- A GUI, daemon, scheduler or remote orchestration, and running on Windows or macOS.
- Client-side data and CMaNGOS core changes.

## Acceptance checks

- [x] With a valid config, an eligible character, an unchanged data set and a report made by `plan`, `apply` exits 0, prints the target character, its new identifier, the target account, the backup path and the number of rows written, and the character exists on the target account.
- [x] The terminal output names the target character and identifier, the target account, the backup path and the number of rows written, and no file is written after the backup.
- [x] The written rows carry the new character identifier and no source character identifier; item instances and pets have identifiers that were free before the run; kept, mapped, dropped and reset references match the report.
- [x] A report changed by one byte, or a report made before the target data changed, makes `apply` exit 3, name the report file and write nothing; both databases hold the same rows afterwards as before.
- [x] An unknown character, an unknown account, or an online source character stops the run with the same message and exit code as `plan`.
- [x] A target name already in use stops the run, names the existing character, and writes nothing; applying the same report twice is refused and the second run writes nothing.
- [x] With the target server running, `apply` refuses, names the realm and port, and writes nothing; with the server stopped, the same command succeeds.
- [x] An existing backup path exits 2 and writes nothing.
- [x] When the backup directory does not exist, `apply` exits 2 and writes nothing; when the dump itself fails, it exits 3, writes nothing and leaves no partial file.
- [x] When the target database user may not insert, the run stops with exit 3 and the characters database is unchanged.
- [x] A write that fails partway leaves the characters database in its pre-run state, with no partial character and no deleted rows.
- [x] Loading the backup into an empty database recreates every row of the target characters database as it was before the run.
- [x] After a successful run the source database holds the same rows as before, and the target world and realmd databases are unchanged.
- [x] `apply` succeeds while the source server runs, and the source character is still playable afterwards.
