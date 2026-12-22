# Functional analysis: Plan a TBC to WotLK copy

## Context

Epic 02 story 02 defined `plan`, and story 01 registered the TBC → WotLK direction and its policy. This story makes `plan` build a TBC → WotLK report whose written rows are shaped by the WotLK target schema; the planning contract is otherwise unchanged.

## Users and actors

- **Admin:** reviews a TBC → WotLK plan before story 03 applies it.
- **TBC source character:** named in the plan, offline and read-only.
- **WotLK target stack:** read for the account, free name, schema columns and target references.
- **Maintainer:** keeps the target-shaped row rule working when schemas differ.

## Current behaviour

`plan` already resolves the TBC → WotLK direction and classifies the character, but written rows keep the TBC column shape. The WotLK schema has no `item_instance.itemTextId`, no pet loyalty/training fields and no `item_text` table, so a plan would carry columns the WotLK target cannot accept.

## Desired behaviour

`plan` keeps epic 01 and 02's contract for TBC → WotLK with WotLK-shaped rows:

- eligibility uses the WotLK cap (80), WotLK DBC data and WotLK realmd/characters tables;
- the report lists the TBC → WotLK dropped tables and not-transferred categories, including `item_text` as a table the WotLK target lacks and pet loyalty/training as not transferred;
- source columns absent from a target table are omitted from that written row; target-only columns use WotLK defaults and no WotLK-only content is invented;
- source columns present in WotLK, reference resolution, talent drops, resets and position rules follow the established plan;
- nothing is written to either database and the target server is not checked.

## Requirements

1. `plan` supports TBC → WotLK with epic 01 and 02's arguments, checks, report, summary, determinism, exit codes and read-only behaviour.
2. Written row columns are limited to the columns of the target table: TBC-only `item_instance.itemTextId` and `character_pet` loyalty/training fields are omitted, and target-only columns are left to WotLK defaults.
3. The report lists the TBC → WotLK dropped tables and not-transferred categories, including `item_text` when the target lacks it.
4. TBC source references, talents, resets and target-structure rules keep the established decisions.
5. `plan` writes no database rows and does not check whether the target server is stopped.

## Out of scope

Applying or verifying the copy (story 03); live acceptance (deferred by the user); other directions; new config keys, CLI options or report sections; inventing WotLK-only content.

## Acceptance checks

- [ ] With a valid TBC source / WotLK target config and an eligible TBC character, `plan` exits 0, prints the summary and writes a report naming both expansions and the source/target details; both databases are unchanged.
- [ ] A TBC row carrying source-only columns (`itemTextId`, pet loyalty/training) produces a written row without them, while target-only columns are left to WotLK defaults.
- [ ] The report lists the TBC → WotLK dropped tables and not-transferred categories, including `item_text` when absent from the target.
- [ ] Two runs over unchanged data produce the same report; `plan` succeeds while the target server runs; existing Classic/TBC plan tests are unchanged.
