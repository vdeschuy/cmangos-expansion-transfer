# Technical analysis: Document Windows and macOS support

## Summary

Documentation-only change. Update `README.md` and the comments in `config.example.toml` to describe the portable support added in stories 01 and 02. No production or test files change.

## Current implementation

- `README.md` requirements list says "Linux, the only platform tested so far"; the Install and About/Configuration sections use only POSIX commands and assumptions; there is no check section.
- `config.example.toml` has comments for each key but no note about TOML path escaping on Windows.
- `tests/test_config.py::ConfigTest.test_example_config_has_both_sections` parses the example file and checks its top-level keys.

## Proposed changes

- `README.md`:
  - Requirements: replace the Linux-only bullet with Windows, macOS and Linux support and a note that Linux live acceptance ran while Windows/macOS live runs are deferred and will be recorded when performed.
  - Install: separate `Linux and macOS` and `Windows` command blocks for virtualenv creation, editable install and CLI verification; keep the existing `-e` and Debian/Ubuntu notes.
  - Configuration: add a Windows path paragraph (forward slashes or single-quoted literal TOML strings) and a note that client keys accept a name on `PATH` or a full executable path; keep existing sections and strict-validation note.
  - Add a `Checks` section: `python3 check.py` on Linux/macOS, `py -3 check.py` on Windows (or `python check.py` when `python` is on `PATH`), and `./check.sh` on Linux/macOS delegates to the same check; no server required.
- `config.example.toml`: add one top comment about Windows TOML paths (forward slashes or single-quoted literal strings); keys and values stay identical.
- No change to `src/`, `tests/`, `check.py`, `check.sh` or `pyproject.toml`.

## Data and interfaces

No new config keys, CLI options, commands or report fields. The example config's parsed data remains unchanged.

## Migration and compatibility

No migration. Documentation now matches the cross-platform behavior delivered in stories 01 and 02.

## Risks

- **Claims vs. verification:** the README must not claim Windows/macOS live runs occurred; it states they are deferred and recorded when performed.
- **Markdown style:** keep paragraphs unwrapped, code blocks fenced with language tags and lines under 200 columns per repository conventions.

## Test strategy

- `./check.sh` passes with no code changes; `tests/test_config.py` confirms the example config still parses.
- Live Windows/macOS acceptance remains deferred under the standing waiver.
