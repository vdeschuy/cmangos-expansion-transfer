# Functional analysis: Plan a Classic to TBC copy

## Context

Epic 01 story 02 defined `plan` for TBC → Classic: stack validation, eligibility and target checks, classification of every row, content resolution, report, summary, exit codes and no database writes. Story 01 enabled the Classic → TBC pair. This story makes the same command work in that direction with the Classic → TBC policies; the planning contract is otherwise unchanged.

## Users and actors

- **Admin:** runs `plan` with a Classic character and a TBC account, reviews the report, and decides whether to apply it in story 03.
- **Classic source character:** read-only and offline; its rows are the input.
- **TBC target stack:** read to confirm the account, free name and target references.
- **Maintainer:** extends the rules when CMaNGOS schemas or content data change.

## Current behaviour

`validate` accepts Classic → TBC, but `plan` has no direction policy for it and stops before writing a report; the reader also assumes every source table exists.

## Desired behaviour

`plan` applies epic 01 story 02's stack validation, name and account checks, eligibility rules, row classification, content resolution, report, determinism, exit codes and read-only guarantee to the Classic → TBC direction. Direction-specific behaviour:

- eligibility uses the TBC cap (70), TBC DBC data and TBC realmd/characters tables; every valid Classic character passes the level and race/class checks;
- the report lists the Classic → TBC dropped tables and not-transferred categories, including Classic-only tables and honor/rank columns;
- position, zone and hearth reset to the TBC starting location; learned talents are dropped and itemised; guild, group, mail/auction, account-level and server-state data are not transferred;
- item enchantments use TBC's 11-slot layout: permanent and temporary slots are kept, Classic random property slots move to TBC's property slots, and other TBC slots stay empty; a cleared or unresolvable random property carries no property-slot enchants;
- TBC tables or columns absent from the Classic source contribute no rows or values and are not counted as source tables; TBC-only content is not invented;
- an item, spell or quest reference without a TBC target equivalent is dropped and itemised, never kept as an orphan.

Nothing is written to either database; the target server's state is not checked here and remains an `apply` requirement.

## Requirements

1. `plan` supports Classic → TBC with epic 01 story 02's arguments, stack validation, name/account checks, report, summary, determinism, exit codes and read-only behaviour.
2. Eligibility uses the TBC target cap, DBC data, realmd and characters database; the first failure is named and exits 3.
3. The report lists the Classic → TBC dropped tables and not-transferred categories.
4. Item enchantments translate to TBC's 11-slot layout; untouched TBC slots are empty and a cleared random property leaves its property slots empty.
5. TBC tables or columns the Classic source lacks yield no source rows or values and are not reported as source tables; no TBC-only content is invented.
6. Unresolvable item, spell or quest references are dropped and itemised.

## Out of scope

Applying the plan, backups, receipt and verification (story 03); other directions; new config keys, CLI options or report sections; inventing content or TBC-only abilities; preserving position, zone or hearth; automatic gear optimisation; bulk/account/GUI work.

## Acceptance checks

- [ ] A valid Classic source / TBC target config with an eligible Classic character and free target name makes `plan` exit 0, print the summary and write a report naming the source GUID, character and target account; both databases are unchanged.
- [ ] Unknown character, unknown account, ineligible character or taken target name is refused naming the first problem, with no report.
- [ ] A wrong pair, stale schema or missing DBC stops before any character row is read with the same error and exit code as `validate`.
- [ ] Two runs over unchanged data produce the same report; `plan` succeeds while the target server runs.
- [ ] Learned talents are dropped and itemised; position, zone and hearth reset to the TBC start; no corpse row is copied.
- [ ] Classic 7-slot enchantments land in TBC's 11-slot layout (permanent/temporary and property slots 8-10, other slots empty); a dropped random property leaves its property slots empty.
- [ ] A Classic source missing TBC-only tables or columns plans without error, invents no values, and omits those tables from source counts.
- [ ] Unresolvable item, spell or quest references are dropped and itemised; the report lists the Classic → TBC dropped tables and not-transferred categories.
