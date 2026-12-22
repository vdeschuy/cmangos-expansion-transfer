# Functional analysis: Enable the Classic to TBC direction

## Context

Epic 01's validation already knows all three expansions; only the supported-pair check restricts transfers to TBC → Classic. This story adds Classic → TBC to validation. It reads no character data and writes nothing.

## Users and actors

- **Admin:** configures a Classic source and TBC target and runs `validate`.
- **Classic source and TBC target stacks:** each validated read-only against its own core tree and DBC set.

## Current behaviour

A valid Classic source / TBC target configuration fails with `unsupported transfer from classic to tbc` before either stack is read.

## Desired behaviour

`validate` accepts Classic → TBC by the same rules as TBC → Classic: each stack is checked against its own expansion's core revisions, world prefix, required DBC files and race/class sentinels, and a shared characters database is refused. Other pairs stay unsupported. The summary, exit codes and read-only behaviour are unchanged.

## Requirements

1. Accept Classic → TBC alongside TBC → Classic.
2. Validate both stacks by their own expansion's schema and DBC rules, including TBC's `CharTitles.dbc` requirement and the race/class sentinels.
3. Refuse every other pair before reading a stack, naming both expansions and exiting 3; keep refusing a shared characters database, naming it.
4. Keep the config format, summary, exit codes, read-only behaviour and TBC → Classic path unchanged; `plan` and `apply` change only in stories 02 and 03.

## Out of scope

Planning or applying the direction (stories 02 and 03); other transfer pairs; new config keys, commands, options or exit codes; changes to schema or DBC rules.

## Acceptance checks

- [x] A valid Classic source / TBC target config prints both stacks and their versions and exits 0; TBC → Classic still validates as before.
- [x] Other pairs are refused before any stack is read, name both expansions and exit 3.
- [x] Classic schema or prefix mismatches, Classic DBC sentinels (blood elf, draenei, death knight) and TBC DBC requirements (`CharTitles.dbc`, blood elf/draenei present, no death knight) are refused naming the stack or file.
- [x] A shared characters database is refused naming it; validation reads no character rows and changes no database.
- [x] Existing TBC → Classic tests pass.
