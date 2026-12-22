# Functional analysis: Portable file and database client I/O

## Context

The tool reads and writes UTF-8 text files and talks to the MySQL or MariaDB client through captured subprocesses. The four directions and their schemas already work; this story removes host-dependent newline translation and locale-dependent client encoding so a reviewed report and a database connection behave the same on Windows, macOS and Linux.

## Users and actors

- **Admin:** runs `plan` on one host, reviews the report, then runs `apply` against the same reviewed report; uses non-ASCII names in the source data.
- **MySQL or MariaDB client:** receives UTF-8 scripts and emits UTF-8 query results and dumps, regardless of the host code page.
- **Reviewed report:** its bytes are the contract between `plan` and `apply`.

## Current behaviour

- `plan` writes its report in text mode, so Windows translates every `\n` to `\r\n`; `apply` compares the rebuilt report encoded with `\n` against the file's bytes and would refuse a report that was just produced on the same Windows machine.
- Database client subprocesses decode and encode text with the host default encoding instead of UTF-8, and do not set the client character set, so non-ASCII data or scripts depend on the Windows code page or local defaults.

## Desired behaviour

- Reports are always written as UTF-8 bytes with LF line endings on every platform; a report produced by `plan` compares byte-for-byte equal in `apply` on the same platform.
- Database query, script and dump subprocesses use UTF-8 for captured text and stdin, and pass `--default-character-set=utf8` to the client so query results and dumps are UTF-8 regardless of host locale.
- Existing error messages, exit codes, config keys, report contents and backup checks stay unchanged.
- On Linux the report bytes and double-UTF-8 data remain identical to today.

## Requirements

1. `plan` writes the report as UTF-8 with LF line endings without text-mode newline translation.
2. `apply` verifies the reviewed report against the rebuilt report using the same bytes, so a `plan` report from the same platform passes without conversion.
3. Database query and script commands pass the UTF-8 client character set and run subprocesses with UTF-8 encoding for input and output.
4. The dump command passes the UTF-8 client character set and runs with UTF-8 encoding; the dump file contents and completion marker check are unchanged.
5. Existing commands, arguments, errors, exit codes and report content are unchanged.

## Out of scope

- The portable repository check and POSIX-only test assertions (story 02); documentation (story 03); new commands, options or config keys; server-side CMaNGOS changes; changing report text or dump format.

## Acceptance checks

- [ ] A report written by `plan` is UTF-8 bytes with `\n` newlines; rereading it and running the reviewed-report check succeeds on the platform that wrote it.
- [ ] Database query and script commands include `--default-character-set=utf8`; the subprocess is called with UTF-8 encoding, including text sent on stdin.
- [ ] The dump command includes `--default-character-set=utf8` and its subprocess uses UTF-8 encoding; the dump file and completion check are unchanged.
- [ ] Existing plan, apply, db and backup tests pass with updated assertions for the new client argument and encoding.
