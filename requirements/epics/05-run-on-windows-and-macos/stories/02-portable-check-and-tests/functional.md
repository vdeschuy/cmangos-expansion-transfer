# Functional analysis: Portable check and tests

## Context

Epic 05 story 01 made report files and database clients platform-independent. The repository check and some tests still assume POSIX: `check.sh` needs bash, two CLI tests assert POSIX-rendered paths, one database test asserts POSIX file mode bits, and one subprocess test leaves text decoding to the host locale. This story makes the check entry point and the test suite work on Windows, macOS and Linux.

## Users and actors

- **Maintainer or admin:** runs the repository check on any supported host after changing code or content data.
- **POSIX admin:** keeps using `./check.sh` as before.
- **Windows or macOS admin:** runs the same check through a Python entry point without needing bash.

## Current behaviour

- `./check.sh` is a bash script that assumes `python3` and POSIX shell features; Windows has no bash by default.
- `tests/test_cli.py` and `tests/apply/test_review_plan.py` format `Path("/tmp/...")` and assert the literal `/tmp/...`, which Windows renders with backslashes.
- `tests/test_db.py` asserts the defaults file mode is `0o600`, which Windows does not represent with POSIX mode bits.
- `tests/test_cli.py` runs the module-help subprocess with locale-default text decoding while the story 01 tool now uses explicit UTF-8.

## Desired behaviour

- A portable Python check entry point at the repository root compiles `src` and `tests` and runs the unittest suite with the current interpreter and `src` on `PYTHONPATH` using the platform path separator; it exits with the first failing command's status.
- `./check.sh` delegates to that entry point on POSIX, so both commands run the same steps.
- Tests render and assert paths through the platform's own `Path` formatting instead of hardcoded POSIX paths; the POSIX file-mode assertion runs only on POSIX while credential content and cleanup are still tested on every platform; the module-help subprocess uses explicit UTF-8.
- Existing checks, test outcomes and tool behaviour are unchanged.

## Requirements

1. Provide a portable repository check entry point runnable as `python check.py` on Windows, macOS and Linux.
2. Keep `./check.sh` working on POSIX and delegating to the same check logic.
3. Remove POSIX-only path and file-mode assumptions from the test suite without dropping the underlying checks.
4. Keep the suite deterministic and passing with the existing test runner; no production behaviour changes.

## Out of scope

- Documentation updates (story 03); new test frameworks or dependencies; changing compiler/test commands beyond making them portable; production code changes; live Windows/macOS acceptance (deferred).

## Acceptance checks

- [ ] `python check.py` compiles the package and tests and runs the suite, exiting 0 on success and non-zero on failure.
- [ ] `./check.sh` runs the same check and passes on Linux.
- [ ] The CLI, review-report and database tests contain no POSIX-only path rendering or mode-bit assertions that fail on Windows; the POSIX mode check still runs on POSIX.
- [ ] The full test suite passes with no production file changes.
