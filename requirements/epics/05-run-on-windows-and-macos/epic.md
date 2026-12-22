# Epic 05: Run on Windows and macOS

## Outcome

One CMaNGOS admin can run `validate`, `plan` and `apply` on a Windows or macOS admin host with the same reviewed plan, explicit losses, playable result and backup guarantees as on Linux; the source character stays unchanged and the repository check runs there too.

## Scope

- The Python command-line tool and its repository check on Windows and macOS; CMaNGOS server trees and databases stay as the admin runs them.
- Same commands, config keys, report format, exit codes and supported directions as Linux.
- Platform-independent file bytes: reports are written and compared as UTF-8 with LF line endings, and database dumps keep their completion check and restore shape.
- Platform-independent database client input and output: MySQL and MariaDB queries, scripts and dumps use an explicit UTF-8 encoding and client character set instead of the host locale or code page.
- A portable check entry point that compiles and tests the package on every platform; `check.sh` stays usable on POSIX.
- Tests without POSIX-only assumptions (hardcoded POSIX path rendering and file mode bits), so the suite passes on Windows and macOS.
- Documentation and example configuration for Windows and macOS install, virtualenv paths, TOML path syntax and check commands; live acceptance on Windows and macOS is deferred and recorded when run.

## Stories

- `01-portable-file-and-client-io` — reports, database client calls and dumps use explicit UTF-8 and line endings on every platform.
- `02-portable-check-and-tests` — the repository check runs through a portable entry point and the test suite avoids POSIX-only assertions.
- `03-document-platform-support` — the README and example config explain Windows and macOS installation, paths and checks.

## Dependencies

- Approved brief and roadmap; epic 04.
- A Windows or macOS host with Python 3.11+ and a MySQL or MariaDB client for live acceptance; access to CMaNGOS server trees and databases for live runs.

## Done when

- `validate`, `plan` and `apply` behave the same on Windows and macOS as on Linux, including UTF-8 names and reviewed report comparison.
- The portable check entry point runs the same compile and test steps as `check.sh`, and the suite passes without POSIX-only assumptions.
- The README and example config cover Windows and macOS installation, paths and check commands.
- The test suite passes on Linux with no change to existing behaviour or report bytes.
- Live Windows and macOS runs are recorded when performed; until then they remain explicitly deferred.

## Not in scope

- Running or porting CMaNGOS servers themselves on Windows or macOS.
- New commands, config keys, options, exit codes, directions or transfer policies.
- A GUI, daemon, scheduler, remote orchestration or cross-host database support.
- Client-side data, CMaNGOS core changes or a built-in rollback command.
