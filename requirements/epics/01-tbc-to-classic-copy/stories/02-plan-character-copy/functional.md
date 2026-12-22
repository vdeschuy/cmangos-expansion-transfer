# Functional analysis: Plan one character copy

## Context

Story 01 lets an admin prove that a TBC source and a Classic target are the databases and DBC sets they meant. That is not enough to copy: the admin must also name one source character, learn whether that character may be copied at all, and see every row that would be kept, mapped, dropped or reset before any target write. This story adds a `plan` command that reads the source character and the target content data, produces that reviewable report, and writes nothing. Applying the plan belongs to the next story.

## Users and actors

- **Admin (primary):** runs the planning command with one source character name and one target account name, reads the eligibility result and the full plan, and decides whether to apply it in the next story. Needs the report to name the resolved character and account precisely, with every loss explicit.
- **TBC source character:** the one character named on the command line, read-only. Its rows are the input, and it must be offline so the plan matches what would be copied.
- **Classic target stack:** the configured target databases and DBC set, read only to confirm the account exists, the name is free, and each referenced target ID resolves.
- **Maintainer:** extends the keep, map, drop and reset rules when CMaNGOS schemas or content data change; needs planning to be deterministic and testable without a running server.

## Current behaviour

Today the tool stops at the stacks. `validate` proves that the configured TBC source and Classic target exist, match their core trees and carry the expected DBC sets, then exits. It never reads a character row, so it cannot say whether a named character exists, whether that character may be copied to Classic, or what the copy would keep, map, drop or reset.

The admin's alternative is the manual route the brief describes: dump or query the source rows and edit them into the Classic schema by hand, deciding each loss without a reviewable list.

## Desired behaviour

The admin runs one planning command with the config path, the source character name and the target account name. The command first applies the same stack validation as `validate`, then resolves the character by name, ignoring case, in the configured source characters database. A missing name stops the run with a message naming the value.

Before producing a plan, the tool checks eligibility and stops at the first failure:

- the character is level 60 or lower;
- its race and class exist in the Classic target's race and class data;
- the character is offline in the source;
- the target account exists in the target realmd database;
- the target character name is free;

An eligible run classifies every source row that belongs to the character. Kept rows are summarised per source table with a count. Mapped, dropped and reset rows are itemised, each with its ID and a reader-facing name from the source or target content data, whichever has one: a dropped spell or item still reads as a name. A mapped row shows the source ID and the resolved target ID; a reset row shows the value it falls back to.

The report is written to a file, and the terminal shows a short summary: the character, the target account, the report path, and the count per category. The report names the source GUID and the target account, so the admin can confirm the exact character before `apply`.

Learned talents are not carried: the spells, auras and action buttons they granted are dropped and itemised, so the character starts with every talent point free. The character is always placed at the Classic starting location for its race and class, and its hearth is set to that location. The original position, zone and hearth are not preserved, and a corpse row is never copied.

Nothing is written to either database. Whether the target server is stopped is not checked here; it is an `apply` requirement in the next story.

## Requirements

1. The tool provides a `plan` command with a required config path, source character name and target account name.
2. `plan` applies the same stack validation as `validate` before reading any character row, and stops with the same error and exit-code behaviour.
3. The tool resolves the source character by name, ignoring case, in the configured TBC characters database. A missing name stops the run, names the requested value and exits 3.
4. The tool confirms that the target account exists in the target realmd database. A missing account stops the run, names it and exits 3.
5. The tool refuses an ineligible character before building the plan and names the first failed condition: level above 60, race or class absent from the Classic data, character online, or the target character name already in use.
6. A taken target name stops the run, names the existing target character with its GUID, and exits 3. The plan never replaces a character.
7. Every row the copy would touch is classified as kept, mapped, dropped or reset. A mapped row names the target ID; a dropped row has no target equivalent; a reset row names the value it falls back to.
8. Kept rows are summarised per source table with a count. Mapped, dropped and reset rows are itemised with their IDs and, where the source or target data provides one, a reader-facing name.
9. The plan is written to a file and names the source GUID, source character name, target account and the report contents. The terminal shows a short summary with the character, account, report path and count per category.
10. `plan` writes nothing to either database; the report file is its only write. It does not check whether the target server is stopped.
11. Repeated runs against unchanged data produce the same plan.
12. Exit 0 for a complete plan, 2 for config or usage errors, 3 for validation or eligibility failures; the first problem is reported.
13. If the report file already exists, the run stops, names the file and exits 2; a reviewed plan is never overwritten.
14. The copied character's position, zone and hearth are reset to the Classic starting location for its race and class, and no corpse row is copied.
15. Learned talents are never transferred: their spells, auras and action buttons are dropped and itemised, so every talent point is available in the target.
16. Each item's enchantment slots are rebuilt in the target's layout: the permanent and temporary slots are kept, a random property's enchants move to the target's property slots, and a slot the target has no room for is dropped.

## Out of scope

- Applying the plan or writing anything to either database; that is story 03.
- Backups, rollback and in-game verification; stories 03 and 04.
- Stopping, starting or watching either server; the admin owns the downtime window.
- Creating the target account or character, or renaming either.
- Changing, retiring or deleting the source character.
- Bulk or multi-character runs, and accounts, guilds, mail, auctions or realms as first-class objects.
- Inventing replacement items, spells or quests when Classic has no equivalent; the plan reports the loss, and only an explicit alias can map it.
- Automatic gear optimisation or item substitution.
- Directions other than TBC to Classic; those arrive in later epics.
- Preserving the original position, zone and hearth when Classic also has the map; every copy lands at its race's starting location for now.
- Client-side data and CMaNGOS core changes.
- A GUI, daemon, scheduler or remote orchestration.
- Hand-editing the plan to change what `apply` does.

## Acceptance checks

- [x] With a valid config and an eligible level-60 character whose target name is free, `plan` exits 0, prints the character, account, report path and per-category counts, and writes a report naming the source GUID, character and target account.
- [x] The report summarises kept rows per source table and itemises every mapped, dropped and reset row with its ID, plus a reader-facing name from the source or target data where one exists.
- [x] An unknown source character name exits 3 and names the requested name.
- [x] An unknown target account exits 3 and names the account.
- [x] A character above level 60, of a race absent from Classic, or of a class absent from Classic is refused with that condition named, and no report is written.
- [x] An online source character is refused, and no report is written.
- [x] A target name already in use is refused, names the existing character, and no report is written.
- [x] A wrong expansion pair, a stale schema or a missing required DBC file stops the run before any character row is read, with the same exit code and message as `validate`.
- [x] Both databases hold the same rows after a plan run as before it.
- [x] Two plan runs over unchanged data produce the same report content.
- [x] `plan` succeeds while the target server is running; stopping it is not required.
- [x] A character with learned talents lists every talent spell it knows as dropped, and no talent spell, aura or action button is planned for writing.
- [x] An item with a random property carries the property's enchants in the target's property slots, and an item with more enchantment slots than the target supports carries only the ones it can hold.
