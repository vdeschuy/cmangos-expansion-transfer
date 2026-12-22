# Functional analysis: Document Windows and macOS support

## Context

The tool, report/dump I/O, repository check and test suite are now portable across Windows, macOS and Linux. The README still states that Linux is the only tested platform and shows only POSIX install commands; the example config does not explain Windows TOML path syntax; the portable check entry point is undocumented. This story updates the user-facing documentation to match the implemented support.

## Users and actors

- **Windows or macOS admin:** needs install, CLI, configuration and check instructions that work on their platform.
- **Linux admin:** keeps the existing commands and `./check.sh`.
- **Maintainer:** needs the README to state honestly what has been verified on each platform.

## Current behaviour

- README requirements say "Linux, the only platform tested so far" and install/check examples use only POSIX virtualenv paths and bash.
- README does not mention the portable `python check.py` entry point or how TOML expresses Windows paths and client executable paths.
- `config.example.toml` comments assume POSIX paths and do not warn about TOML backslash escaping.

## Desired behaviour

- README requirements list Windows, macOS and Linux, and state that Linux live acceptance has been run while Windows and macOS live runs are deferred until recorded.
- Install and run instructions give both POSIX (Linux/macOS) and Windows commands, covering virtualenv creation, editable install and the CLI check.
- Configuration guidance explains Windows TOML paths (forward slashes or single-quoted literal strings) and client executable names or full paths.
- A Checks section documents `python3 check.py` on Linux/macOS, `py -3 check.py` or `python check.py` on Windows, and `./check.sh` on Linux/macOS.
- `config.example.toml` includes a comment about Windows TOML path syntax; its keys, sections and defaults are unchanged.
- No production or test code changes.

## Requirements

1. Replace the Linux-only platform requirement in the README with Windows, macOS and Linux support and the deferred-until-recorded live-acceptance note.
2. Document Windows and POSIX install, virtualenv and CLI invocation commands.
3. Document the portable check entry point and the existing `check.sh` wrapper.
4. Document Windows path and client-path syntax in the README and example config without changing example config keys or values.
5. Keep existing usage, configuration and note text accurate and unchanged where still correct.

## Out of scope

- Running live Windows or macOS acceptance (deferred); production or test changes; new commands, options or config keys; changing CMaNGOS server instructions; packaging/installer changes.

## Acceptance checks

- [ ] README no longer says Linux is the only platform tested and clearly states the deferred Windows/macOS live acceptance.
- [ ] README shows how to create a virtualenv, install, check the CLI and run checks on Windows and macOS/Linux.
- [ ] README explains Windows TOML paths and client executable paths.
- [ ] `config.example.toml` explains Windows path quoting and still parses to the same sections.
- [ ] `./check.sh` passes with no code or test changes.
