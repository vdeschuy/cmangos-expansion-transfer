# Functional analysis: Enable the WotLK to TBC direction

## Context

Validation already knows all three expansions and the three earlier pairs. This story adds WotLK → TBC to validation and registers the direction policy. It reads no character data and writes nothing.

## Users and actors

- **Admin:** configures a WotLK source and TBC target and runs `validate`.
- **WotLK source and TBC target stacks:** validated read-only against their own core trees and DBC sets.

## Current behaviour

A valid WotLK source / TBC target configuration fails with `unsupported transfer from wotlk to tbc` before either stack is read.

## Desired behaviour

`validate` accepts WotLK → TBC with the existing rules: each stack is checked against its own expansion's revisions, world prefix, required DBC files and race/class sentinels, including the TBC target lacking the death knight class; a shared characters database is refused. Other pairs stay unsupported. Summary, exit codes and read-only behaviour are unchanged.

## Requirements

1. Accept WotLK → TBC alongside the existing supported pairs.
2. Validate both stacks by their own expansion's schema and DBC rules.
3. Refuse every other pair before reading a stack, naming both expansions and exiting 3; keep refusing a shared characters database.
4. Keep the config format, summary, exit codes, read-only behaviour and existing directions unchanged.

## Out of scope

Planning or applying WotLK → TBC (stories 02 and 03); other pairs; new config keys, commands, options or exit codes; schema or DBC rule changes.

## Acceptance checks

- [ ] A valid WotLK source / TBC target config prints both stacks and their versions and exits 0; existing supported pairs still validate.
- [ ] Other pairs are refused before a stack is read, name both expansions and exit 3.
- [ ] WotLK schema/prefix mismatches or DBC failures are refused naming the stack or file; the TBC target rejects a death knight class sentinel.
- [ ] A shared characters database is refused; validation reads no character rows and changes no database.
- [ ] Existing validation, plan and apply tests pass.
