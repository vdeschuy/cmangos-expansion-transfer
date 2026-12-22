# Architecture

This page follows one source row from the query that reads it to the statement that writes it, then names the rules that are easy to miss. It describes the code as it is, not a plan.

## What the tool does

`cmangos-expansion-transfer` copies one character from one CMaNGOS expansion's characters database into another. It never writes the source database.

Three commands:

- `validate` checks the configuration, both schemas and both DBC sets.
- `plan` decides what every row becomes and writes a Markdown report. It writes nothing else.
- `apply` rebuilds that plan, refuses unless the rebuilt report matches the reviewed file byte for byte, backs up the target characters database and writes the character in one transaction.

## The pipeline at a glance

```text
cli.main
├── validate → validate/command.py
├── plan     → plan/build.py ──→ plan/report.py
└── apply    → apply/copy.py  ──→ apply/review_plan.py, probe_realm.py,
                                  backup_characters.py, target_identifiers.py, write.py
```

Shared below them: `config.py`, `expansion.py`, `db.py`, `dbc.py`, `rows.py`, `errors.py`.

`plan/build.py` is the pipeline in seven steps:

```text
require_stacks_usable → read_subject → require_eligible → require_target_ready
→ gather_content → decide_character → assemble_plan
```

`gather_content` is where the catalogs, the target schema, the start location and the direction meet; `decide_character` is a pure decision over data already read.

## One row, end to end

The example is a TBC `character_spell` row for Adrenaline Rush, spell 13750.

**1. Read.** `read_source_character` runs `SELECT * FROM character_spell WHERE guid = 189`. It reads the column types once with `read_column_types_by_table`, then `SourceCharacter.from_tables` builds a `CharacterSpellRow`:

```python
CharacterSpellRow(guid=189, spell=13750)      # values keeps every column as stored
```

The stored text `"13750"` became an `int` exactly once, at this boundary.

**2. Decide.** Adrenaline Rush is a learned talent, so `split_talents` owns it. It returns a decision and a `SourceCharacter` with that row removed:

```python
RowDecision(
    table_name="character_spell",
    outcome=Outcome.DROPPED,
    source_id=13750,
    source_name="Adrenaline Rush",
    note="talent removed; the point is free again",
    category="spell",
)
```

The other rules receive the reduced character, so none of them needs to know talents exist.

**3. Derive.** `PlanDecisions.written_rows` skips the decision because it has no target values. `render_report` flattens every decision and field change into the report's lines, so the row appears under `## Dropped rows`.

**4. Write.** `apply` rebuilds the plan, compares the rendered text with the reviewed file, checks the realm is silent, dumps the target database, allocates new identifiers, and turns `written_rows` into `INSERT` statements inside one transaction. The talent row is not among them; absence *is* the drop.

Each step changes the row's shape:

```text
stored text → TableRow (typed fields + full values) → RowDecision
            → RowToWrite → SQL text
```

## The decision model

- **`RowDecision`** — one per source row. Its outcome is `KEPT`, `MAPPED` or `DROPPED`; it carries the values to write (none when dropped), any field changes, and the note the report prints.
- **`FieldChange`** — one per field changed inside a written row. It is `MAPPED` or `RESET`, names the columns, the old and new values, the reference it belongs to, and its report sentence. A pet's action bar is a field; so is an item's `enchantments`.
- **`PlanDecisions`** — the whole copy. Everything else is derived: `written_rows`, `kept_by_table`, `counts`, `field_changes`.

The invariant: every written row comes from exactly one decision, a dropped row has no values, and a report line is a rendering of a decision or a field change, never a second record of one.

## The rules that are easy to miss

- **A dropped bag takes its contents.** An item inside a bag whose entry does not survive is dropped with the note `inside dropped bag <guid>`.
- **A dropped pet takes its spells, auras, cooldowns and declined name.** Those rows never receive decisions, so they are never written.
- **An item's dependants follow the item.** Inventory slot, gift, loot and text rows are kept only when their item is kept or mapped.
- **A table the target lacks is dropped whole.** Classic has no `character_declinedname`; its rows, counts and report lines disappear together.
- **A talent is dropped in one place.** Spells, auras and the action buttons that point at them.
- **A malformed packed field has one stated policy.** A pet action bar with a non-numeric token is reset to the default and itemised; a malformed `enchantments` string stops the read with `table.column` named.

## Resolving a reference

`resolve_reference` in `plan/decisions/resolve.py` gives one reference three outcomes:

1. **Kept** — the target has the same ID and the names agree, or one side has no name.
2. **Mapped** — the target has exactly one record with the source's name.
3. **Dropped** — anything else.

A name shared by several target records is never guessed. That is why Evasion is not copied: Classic names four different spells "Evasion", and the tool refuses to pick one for you.

The two catalogs come from `read_dbc_catalog` and `read_world_catalog` in `plan/content/read.py`, and the world read runs twice. The source read takes the IDs the character refers to (`used_world_ids_by_category`) and nothing else. Those IDs are candidates: the catalog keeps only the rows the source world database returned, so a dangling reference is absent rather than copied into the plan. The target read takes the same IDs plus the source catalog's names, because an ID does not survive an expansion change, since the target's 3030 need not be the source's 3030, while a name does. A row that matched on name alone therefore enters the target catalog under an ID the character never used. That is intended: the catalog answers "does the target know this record", and the name index needs those rows to name the mapping it offers.

## Safety rails

- The source database is read-only; there is no write path to it.
- `plan` writes one report and nothing else, and refuses to overwrite it.
- `apply` re-renders the plan and compares it with the reviewed file before touching anything.
- It refuses while a target realm answers, and while a written table is not InnoDB.
- It writes a full dump of the target characters database before the first insert.
- All inserts run in one transaction, and a post-commit check proves the character arrived.
- Exit codes: 0 success, 2 configuration or usage, 3 validation, eligibility, mismatch, dump or write. The first problem is the one reported.

## Why there is no database driver

The tool is standard-library only. `pyproject.toml` declares no dependencies, so an install needs no package index, and the MySQL client is already required for the backup dump.

The cost is real and accepted: values are rendered into SQL text rather than bound; the client prints text, which is why the row classes convert at the boundary; and transactions are sent as one script on stdin. The reasoning is repeated beside the empty dependency list so the next contributor meets it where it is enforced.

The decision would be reopened by cross-platform support, a rule that needs parameter binding, or a row class that cannot be typed from the schema.

## Where things live

| Path | Holds |
| --- | --- |
| `cli.py` | argument parsing, the three commands, exit codes |
| `validate/` | configuration, schema and DBC version checks |
| `plan/build.py` | the seven pipeline steps and the plan file |
| `plan/character.py` | reading the character into named, typed fields |
| `plan/content/` | catalog types, DBC and world reads, used IDs |
| `plan/decisions/` | the decision model in `model.py`, reference resolution in `resolve.py`, one module per rule, and the ordered composition |
| `plan/rows/` | one row class per copied table |
| `plan/directions/` | one module per source-to-target pair and its wording |
| `plan/report.py` | rendering a plan as Markdown |
| `apply/` | re-planning, refusing, dumping, identifiers, SQL and the transaction |
| `rows.py` | the typed row foundation and value conversion |
| `db.py`, `dbc.py`, `config.py`, `expansion.py`, `errors.py` | the shared plumbing |
