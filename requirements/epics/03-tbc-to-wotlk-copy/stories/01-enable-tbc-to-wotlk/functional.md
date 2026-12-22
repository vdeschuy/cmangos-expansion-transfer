# Functional analysis: Enable the TBC to WotLK direction

## Context

Epic 02's validation already accepts TBC → Classic and Classic → TBC and knows all three expansions. This story adds the TBC → WotLK pair to validation. It reads no character data and writes nothing.

## Users and actors

- **Admin:** configures a TBC source and WotLK target and runs `validate`.
- **TBC source and WotLK target stacks:** validated read-only against their own core trees and DBC sets.

## Current behaviour

A valid TBC source / WotLK target configuration fails with `unsupported transfer from tbc to wotlk` before either stack is read.

## Desired behaviour

`validate` accepts TBC → WotLK with the existing rules: each stack is checked against its own expansion's core revisions, world prefix, required DBC files and race/class sentinels, including WotLK's `CharTitles.dbc`, `Achievement.dbc` and death knight class; a shared characters database is refused. Other pairs stay unsupported. Summary, exit codes and read-only behaviour are unchanged.

## Requirements

1. Accept TBC → WotLK alongside the existing supported pairs.
2. Validate both stacks by their own expansion's schema and DBC rules.
3. Refuse every other pair before reading a stack, naming both expansions and exiting 3; keep refusing a shared characters database.
4. Keep the config format, summary, exit codes, read-only behaviour and established directions unchanged.

## Out of scope

Planning or applying TBC → WotLK (stories 02 and 03); other pairs; new config keys, commands, options or exit codes; schema or DBC rule changes.

## Acceptance checks

- [ ] A valid TBC source / WotLK target config prints both stacks and their versions and exits 0; existing supported pairs still validate.
- [ ] Other pairs are refused before a stack is read, name both expansions and exit 3.
- [ ] WotLK schema/prefix mismatches or DBC failures (`CharTitles.dbc`, `Achievement.dbc`, race/class sentinels) are refused naming the stack or file.
- [ ] A shared characters database is refused; validation reads no character rows and changes no database.
- [ ] Existing validation, plan and apply tests pass.
