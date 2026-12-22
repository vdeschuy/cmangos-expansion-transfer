# Technical analysis: Portable check and tests

## Summary

Add a root `check.py` that mirrors `check.sh` with `sys.executable`, `Path` and `os.pathsep`, and make `check.sh` delegate to it. Then remove POSIX-only assumptions from four test modules. No production package code changes.

## Current implementation

- `check.sh` exports `PYTHONPATH="$PWD/src..."` and `PYTHONPYCACHEPREFIX`, then runs `python3 -m compileall -q src tests` and `python3 -m unittest discover -s tests -t .`.
- `tests/test_cli.py` builds a `PlanSummary` with `Path("/tmp/plan.md")` and an `ApplySummary` with `Path("/tmp/backup.sql")`, then asserts the rendered `/tmp/...` strings; its module-help `subprocess.run` omits `encoding`; several mocked error strings also use `/tmp/plan.md`.
- `tests/apply/test_review_plan.py` uses `Path("/tmp/plan.md")` and asserts `/tmp/plan.md` in the error message.
- `tests/test_db.py` asserts `st_mode & 0o777 == 0o600` in `DefaultsFileTest`, which depends on POSIX mode bits.

## Proposed changes

- New root `check.py` — set `ROOT = Path(__file__).resolve().parent`, `SOURCE_PATH = ROOT / "src"`, `TEST_PATH = ROOT / "tests"` and `BYTECODE_CACHE_PATH = Path(tempfile.gettempdir()) / "cmangos-expansion-transfer-pycache"`; run `[sys.executable, "-m", "compileall", "-q", str(SOURCE_PATH), str(TEST_PATH)]`, then `[sys.executable, "-m", "unittest", "discover", "-s", str(TEST_PATH), "-t", str(ROOT)]` from `ROOT` with `PYTHONPATH` set to `SOURCE_PATH` joined to any existing value using `os.pathsep` and `PYTHONPYCACHEPREFIX` set to `BYTECODE_CACHE_PATH`; return the first non-zero exit code. Print `Compiling...` and `Testing...` around the steps.
- `check.sh` — keep the shebang and `set -euo pipefail`, change directory to the script folder and `exec python3 check.py`; no duplicated compile/test commands.
- `tests/test_cli.py` — use relative `Path("plan.md")` and `Path("backup.sql")` for summary fixtures and assert their platform-rendered names; replace hardcoded `/tmp/plan.md` in mocked error strings with `plan.md` and matching assertions; pass `encoding="utf-8"` to the help subprocess (which implies text mode).
- `tests/apply/test_review_plan.py` — use `Path("plan.md")` and assert `plan.md` in the refusal message.
- `tests/test_db.py` — split `DefaultsFileTest`: one test checks the defaults file content and removal on every platform; a separate `test_defaults_file_mode_is_private` asserts `0o600` and is skipped unless `os.name == "posix"`. Import `os`.
- No changes to `src/` or `tests` outside those files.

## Data and interfaces

No new package types, config keys, CLI options, report fields or exit codes. `check.py` is a repository script, not part of the installed package; it mirrors the check.sh output and exit status.

## Migration and compatibility

No migration. `./check.sh` keeps the same output and outcome on POSIX; Windows and macOS run `python check.py`. Test assertions keep the same behavior coverage on POSIX and skip only the POSIX-specific mode check where it does not apply.

## Risks

- **POSIX mode skip:** Windows cannot assert POSIX `0o600`; the test explicitly skips there while the credential content and removal tests still run. The temp file still inherits the user's temp-directory ACL.
- **Root script path:** `check.py` only works from a repository checkout, which is its purpose; it resolves its own folder so running it from any current directory works.
- **Approval and live runs:** Windows/macOS live execution is deferred under the standing waiver; `check.py` uses only standard-library, cross-platform APIs and is exercised on Linux through both entry points.

## Test strategy

- Run `python3 check.py` and `./check.sh` on Linux; both compile and run the suite with identical outcomes.
- `./check.sh` with updated tests verifies the split defaults-file tests and relative path assertions.
- No new unit tests for `check.py`; the script is the check runner exercised directly.
