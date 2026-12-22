# cmangos-expansion-transfer

Copy one character between CMaNGOS expansion databases, leaving the source character untouched.

* `validate` checks the configuration, both database schemas and both DBC sets. 
* `plan` resolves one character, checks that it may be copied, and writes a reviewable report of every row the copy would keep, map, drop or reset. 
* `apply` takes such a report, re-checks it, backs up the target characters database and writes the character.

## Requirements

- Python 3.11 or newer.
- A MySQL or MariaDB client and its dump tool (`mariadb` and `mariadb-dump`, or `mysql` and `mysqldump`), either on `PATH` or named with the top-level `mysql_client` and `mysql_dump_client` keys.
- The CMaNGOS core tree and DBC folder for each expansion you configure.
- Windows, macOS or Linux. The test suite and check are portable; live copy acceptance has been run on Linux so far, and Windows/macOS live runs are deferred and will be recorded when performed.

## Install

Use a virtual environment so the system Python stays untouched.

On Linux and macOS:

```bash
python3 -m venv .venv
.venv/bin/pip install -e .
```

On Windows:

```powershell
py -3 -m venv .venv
.venv\Scripts\pip install -e .
```

`-e` installs in editable mode: the command runs the code in `src/`, so later changes need no reinstall. The first install needs network access to fetch the build tools.

On Debian or Ubuntu, install the venv module first if `python3 -m venv` fails: `sudo apt install python3-venv`.

Check the install on Linux and macOS:

```bash
.venv/bin/cmangos-expansion-transfer --help
```

On Windows:

```powershell
.venv\Scripts\cmangos-expansion-transfer --help
```

## Usage

```text
cmangos-expansion-transfer validate --config PATH
cmangos-expansion-transfer plan --config PATH --character NAME --account NAME --report PATH
cmangos-expansion-transfer apply --config PATH --character NAME --account NAME --report PATH --backup PATH
```

`--config` is required; there is no default path. With a valid config, `validate` prints both stacks and exits 0. An invalid config prints one error line to stderr and exits 2.

`plan` reads the named character from the source characters database, checks the target account and the target name, and writes the report. It prints the character, the target account, the report path and the count per decision.

The report path must be a new file. When it already exists the run prints that and exits 2 rather than overwrite a plan someone has reviewed. A missing character, a missing account, an ineligible character or a taken target name prints one line and exits 3, and no report is written. A taken name names the existing character; the admin removes it with the server's own character deletion before copying.

The report is Markdown: the character and account, summary counts, kept rows per table, then every mapped, dropped and reset row with its ID and a name from the source or target data. Tables that are never copied are listed once with the reason, and the categories outside the copy are named at the end.

`apply` takes a report you have reviewed, rebuilds the plan and refuses to continue unless the rebuilt report is byte for byte the one you passed. It then refuses while a target realm answers on its world port, dumps the whole target characters database to `--backup`, and writes the character in one transaction. It prints the source GUID, the target GUID, the account, the backup path and how many rows it wrote. The backup path must be a new file, and nothing is written after the backup except the character itself.

The target name must be free; the tool never replaces a character. Remove the existing one with the server's own character deletion first.

## Configuration

Copy the example and adjust it to your server:

```bash
cp config.example.toml config.toml
```

`config.toml` is git-ignored; only `config.example.toml` is committed.

Each section needs an `expansion` (`classic`, `tbc` or `wotlk`), the database connection, and the two paths. The example uses the database defaults from `mangosd.conf.dist`; `core_path` and `dbc_path` are empty because they depend on where your server is installed. A relative path resolves against the folder that holds the config file.

On Windows, write paths as forward-slash strings (`C:/mangos/core`) or single-quoted literal strings (`'C:\mangos\core'`), because double-quoted TOML strings treat backslash as an escape. The `mysql_client` and `mysql_dump_client` keys accept a client name on `PATH` or a full executable path such as `C:/Program Files/MariaDB 11.4/bin/mariadb.exe`.

Validation is strict: unknown sections and unknown keys are errors, so a typo is reported instead of silently ignored.

## Checks

From the repository root, compile and run the test suite without a running server.

On Linux and macOS:

```bash
python3 check.py
```

`./check.sh` runs the same check on those platforms.

On Windows:

```powershell
py -3 check.py
```

Use `python check.py` if `python` is on `PATH` instead of the launcher.

## Notes

- `plan` writes nothing to either database; its only write is the report file.
- The copy will read the source character and write to the target only; the source database is never modified.
- Back up the target database before the first copy.

## License

MIT, see [LICENSE](LICENSE).
