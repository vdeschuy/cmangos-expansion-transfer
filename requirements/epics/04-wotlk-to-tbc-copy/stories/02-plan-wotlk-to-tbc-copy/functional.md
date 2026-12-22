# Functional analysis: Plan a WotLK to TBC copy

## Context

Epic 03 story 02 made `plan` project written rows onto target table columns, and story 01 registered WotLK → TBC. This story adds the one direction-specific rule needed for a WotLK source: its `character_action` rows carry two action bars (`spec`), while TBC has one; keep only the active spec's rows.

## Users and actors

- **Admin:** reviews a WotLK → TBC plan before applying it.
- **WotLK source character:** offline and read-only; `activeSpec` chooses which action bar is carried.
- **TBC target stack:** read for the account, free name, columns and references.
- **Maintainer:** keeps the WotLK source rules working when schemas differ.

## Current behaviour

Story 01 registered the direction and `plan` projects rows onto TBC columns, but WotLK action rows from both specs are kept; after dropping the `spec` column they can collide on the same TBC `(guid, button)` key.

## Desired behaviour

`plan` keeps the established contract for WotLK → TBC: TBC cap (70), TBC race/class data (a death knight is refused), target account/name checks, reference resolution, talent drops, resets, report and exit codes; nothing is written. Direction-specific behaviour:

- only `character_action` rows whose `spec` matches `characters.activeSpec` (default 0 when absent) are carried; rows from another spec are dropped and itemised with their button and spec;
- WotLK-only source columns absent from the TBC target are omitted from written rows (characters fields, action `spec`, queststatus `itemcount5/6`, item text/played time), and target-only TBC columns use defaults; no WotLK-only content is invented;
- the report lists the WotLK → TBC dropped tables and not-transferred categories, including WotLK systems.

## Requirements

1. `plan` supports WotLK → TBC with the established arguments, checks, report, summary, determinism, exit codes and read-only behaviour.
2. Action rows are restricted to `characters.activeSpec`; rows from another spec are dropped and itemised so no duplicate TBC buttons are written; a source with no `activeSpec` defaults to spec 0.
3. WotLK-only source columns are omitted from written rows; TBC-only columns are left to TBC defaults; no WotLK-only content is invented.
4. The report lists the WotLK → TBC dropped tables and not-transferred categories, including WotLK systems.
5. Death knight sources and characters above level 70 are refused by the established eligibility checks.

## Out of scope

Applying/verifying the copy (story 03, live deferred); other directions; new config/CLI/report sections; inventing WotLK content.

## Acceptance checks

- [ ] A valid WotLK source / TBC target config and eligible WotLK character produces a report naming both expansions and the source/target details; both databases are unchanged.
- [ ] A WotLK character with actions in both specs carries only the active spec's rows; the inactive rows are dropped and itemised; written action rows omit the source-only `spec` column.
- [ ] WotLK-only source columns are omitted, TBC-only defaults apply, and no WotLK-only content is invented.
- [ ] The report lists the WotLK → TBC dropped tables and not-transferred categories, including WotLK systems; a death knight or level-71 character is refused.
- [ ] Existing Classic/TBC and TBC → WotLK plan tests are unchanged; repeated runs agree; plan succeeds while the target server runs.
