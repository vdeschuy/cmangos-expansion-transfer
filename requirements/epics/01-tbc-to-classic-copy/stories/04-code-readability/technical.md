# Technical analysis: Make the copy pipeline readable

Status: **draft.** Complete; awaiting approval.

## Summary

The copy works and was built one rule at a time. This story changes its shape, not its behaviour: one decision per row, typed rows, one rule per module, a build that reads as a pipeline, direction-specific wording separated from shared types, honest names, and one page that walks a row from read to write.

The survey below ranks the modules by what a reader must hold. The nine designs answer the ranking. Every change is guarded by a decision snapshot taken before the first change and by the existing suite.

**What stays.** These are the parts worth protecting, and the story touches none of them:

- **The pipeline shape.** Read, resolve, decide, render, write: each stage has one job, and the writer consumes decisions instead of deciding again.
- **The report as the approval token.** `apply` re-renders the plan and compares it byte for byte with the reviewed file, so a reviewed plan cannot be hand-edited and stale data refuses itself. That guarantee holds *within one copy*; across versions the text may change, and requirement 10 protects the decisions rather than the bytes.
- **Conservative reference resolution.** Same ID and matching names keeps, a unique target name maps, anything else drops. A kept row never keeps a reference the target cannot resolve, and the copy never invents content.
- **Read-only source, one write path, exit codes 0, 2 and 3, one config file, no character in the config.**
- **Deterministic output.** Every list is sorted and nothing carries a timestamp, which is what makes "two runs agree" checkable and the snapshot possible.
- **The apply engineering.** Identifiers taken from the current maximum, one transaction, a full dump before writing, a terminal summary. The right level for a stopped server, and out of this story's scope.

## Survey: what a reader must hold in their head

The ranking asks one question of each module: *what must I hold to be sure of the rule it owns?* It counts lines, distinct concepts, hidden ordering, and how many other files must be opened to answer one question. It is a judgement, not a measurement, but every claim below is backed by the reading that produced this survey.

| # | Module | Lines | What the reader must hold | Why it hurts |
| --- | --- | --- | --- | --- |
| 1 | `classify/items.py` | 281 | The bag cascade, entry mapping, enchant clearing, random-property clearing, four dependant tables | Four passes over the same rows; each reset is recorded both as a mutated value and as a note |
| 2 | `classify/character_row.py` | 201 | 37 resets, 11 hand-written notes, one reference column, target-column filtering, the start location and the hearth | A data table and a rule share a file; what is done and what is reported are computed separately |
| 3 | `plan/reference.py` | 190 | DBC reading, world-table reading, index merging, the decision vocabulary, the resolve rule | Five topics; the "either side has no name, so keep" branch is invisible until you read the condition |
| 4 | `plan/command.py` | 234 | An 18-step build, two dead helpers, report file handling, the summary counts | The body is not in pipeline order; `kept` is counted from a different container than the rest |
| 5 | `classify/pets.py` | 215 | Four child maps, a seven-parameter call, the packed action bar, the pet cascade | Child rows are keyed by a GUID the copy itself invents |
| 6 | `classify/child_tables.py` | 104 | A generic reference loop plus talent filtering | One rule is enforced by removing input rather than by deciding about it |
| 7 | `classify/entries.py` | 61 | Three result containers and two merge rules | The invariant that ties them together lives only in prose |
| 8 | `apply/write.py` | 102 | Write order, identifier rewriting, the `"NULL"` heuristic, the transaction | `"NULL"` is a value and write order is data |
| 9 | `db.py` | 225 | Batch parsing, escape handling, the option file, four schema reads | Typing is lost at one boundary and regained ad hoc everywhere else |
| 10 | `classify/composition.py` | 49 | Eight classifiers in a fixed order, then an absent-table filter | This is the only place where the order of the rules is visible |
| 11 | `apply/target_identifiers.py` | 143 | Three kinds of new identifier and the column table that maps them | A data table and an allocation rule share a file; the table is the only place that knows which columns hold identifiers |

Not ranked: `validate/` (213 lines across three modules) and the small apply helpers (`backup_characters`, `probe_realm`, `review_plan`, `files`). Each is single-purpose, and reading found no trap of the kind ranked above. They stay in scope for the reviewers, not for this story's changes.

The remaining plan modules are either a single rule (`actions`, `cooldowns`, `kept_tables`, `talents`, `referenced`, `start_location`, `enchantments`) or mechanical I/O (`dbc`, `config`, `character`, `report`, `model`). `dbc.py` is long but repetitive in a way that reads easily; length alone is not the ranking.

What the ranking says, in three groups:

- **Rows 1, 2 and 5** share one problem: a cascade (bag contents, pet children) combined with per-field bookkeeping. They are where a reader loses the thread.
- **Rows 3, 7 and 10** share another: one decision represented in several places or behind a mixed module. They are where the design change lands.
- **Rows 4, 8 and 9** are structural: the build, the write path and the database boundary.

Phases follow this ranking rather than file size: the representation first, because everything else gets easier once a row has one decision; then the cascade modules; then the build and the boundary.

## Design 01: one decision per row

The problem is that one row's fate is spread over three containers, and the rule tying them together is prose. The fix is one record per row, with everything else derived.

The record has to allow a row to be *both* written and changed: your belt is kept, and its enchantment slots are reset. Those are different facts about the same row, so they get different fields rather than different containers.

```python
@dataclass(frozen=True)
class FieldReset:
    """One field change inside a written row, with the sentence the report prints."""

    column_names: tuple[str, ...]
    note: str
    old_values: Mapping[str, Value]
    new_values: Mapping[str, Value]


@dataclass(frozen=True)
class RowDecision:
    """What happens to one source row, and every value it needs."""

    table_name: str
    outcome: Decision                     # KEPT, MAPPED or DROPPED
    source_id: int | None
    source_name: str
    target_id: int | None
    target_values: Mapping[str, Value] | None   # None for a dropped row
    field_resets: tuple[FieldReset, ...] = ()
    note: str = ""
```

`Value` is the typed union from requirement 2 (`int | str | None`, later perhaps `float`). `Decision` shrinks to kept, mapped and dropped — the three answers a *reference* can give. `RESET` leaves the enum because it was never a row outcome; it is what happens to fields. That split is the design's main simplification, and it matches what the reading found: the enum was doing two jobs that never met.

**What each consumer does instead.**

| Consumer | Derived from |
| --- | --- |
| `## Kept rows per table` | count of `KEPT` decisions, per table |
| `## Mapped rows` | the `MAPPED` decisions |
| `## Dropped rows` | the `DROPPED` decisions |
| `## Reset rows` | every `FieldReset`, flattened with its owning row's table, ID and name |
| summary counts | kept/mapped/dropped as above; reset = number of `FieldReset` objects |
| the write plan | the decisions whose `target_values` is not `None` |
| the invariant test | every decision is either written or dropped; nothing is both |

The resets survive without changing their text because today's `RESET` entries *are* field changes: thirteen resets for Roshkosh become twelve on the `characters` row plus one on the synthesized `character_homebind` row. The hearth row also becomes a counted decision, because it is written: that is the one deliberate output change, and it makes the kept total agree with the 1095 written rows.

**The absent-table filter moves with them.** Today three lists are filtered separately when the target lacks a table. With decisions, one filter removes the decision whole, so a table the target lacks contributes no written row, no count and no report line — by construction rather than by three matching comprehensions.

**The sort stays total.** The report currently sorts by table, source ID, note, name, target ID, decision and category. The last key is what makes ties impossible. When category disappears, the decision's position in the source read becomes the final tie-breaker, so two identical rows cannot swap places and the snapshot digest stays stable between runs.

**`ItemAdjustments` disappears.** Its `target_entry` duplicates the entry already in the written values, and its two note fields exist only to build report lines. Both become `FieldReset`s on the item decision; nothing needs to remember an adjustment separately from the decision that produced it.

**Two rows are not source rows.** The `characters` row is a source row and also carries resets; `character_homebind` is synthesized from the start location and written. The decision record does not care: both carry `source_id`, and the homebind decision names the location as its source.

**Migration is incremental, not a rewrite.** `classify_character` keeps returning the old `Classification` while a new `PlanDecisions` type grows beside it; `Classification.from_decisions()` derives the old three containers so the report and writer keep working. One classifier group moves per phase, and the adapter is deleted in the last phase, when no caller needs it. That keeps `./check.sh` green after every change, which is the only way a refactor this wide stays reviewable.

**The check.** Before phase 01, record a digest of one fixture character that exercises every rule: for each table the four counts, and a hash of the sorted written rows with their column values. The offline test compares against it at every phase, so "same decisions" is checked without a database. The live character is checked once by hand at the end of the story, against its known counts, because it changes daily and cannot be a fixture.

## Design 02: typed rows

The problem is twofold. The client returns text, and the shapes the text travels in are unnamed: `query_with_columns` returns `tuple[tuple[str, ...], list[list[str]]]`, and `SourceCharacter` stores `dict[str, tuple[dict[str, str], ...]]`. A rule therefore knows neither the table it is reading nor the type of anything in it, and it selects by table-name string.

The design fixes both at once: one class per copied table, typed where the rules use it, complete where they do not.

**The base type.** A row keeps every column, because the `INSERT` must be complete, and exposes typed attributes for the columns a rule actually reads:

```python
Value = int | float | str | None

class TableRow:
    table_name: ClassVar[str]
    values: dict[str, Value]        # every column, untouched ones included

    @classmethod
    def from_values(cls, values: dict[str, Value]) -> "TableRow": ...
```

```python
class ItemInstanceRow(TableRow):
    table_name = "item_instance"

    guid: int
    item_entry: int
    random_property_id: int
    enchantments: tuple[EnchantSlot, ...]   # decoded once, here

    # creatorGuid, giftCreatorGuid and the other columns stay in .values
```

**Where the types come from.** `information_schema.COLUMNS` reports `DATA_TYPE` and `IS_NULLABLE` per column. One query per stack, for all planned tables at once, cached on the client, supplies them; it replaces the separate `read_nullable_columns_by_table` call in `apply`, so the conversion adds no round trip and removes one. `from_values` converts the typed fields and validates them; a value that does not fit raises `ValidationError` naming the table, the column and the value. Columns without a typed field are converted by the same table but stay in `values`.

| `DATA_TYPE` | Python |
| --- | --- |
| integer types | `int` |
| `double`, `float` | `float` |
| `decimal` | `str` — exact as stored; no rule does arithmetic on it |
| text, date and enum types | `str` |
| binary types | refused with a clear error; no planned column is binary, and a silent conversion would be worse than a failure |

**One home for the shapes.** `TableRow`, `Value` and the schema lookup live in a top-level `rows.py`, so `db.py` can build rows without importing the planner. The per-table classes live in `plan/rows/`, grouped like the rules they serve; `plan/rows/character.py` holds `CharactersRow` and `CharacterSpellRow`, `plan/rows/items.py` holds `ItemInstanceRow`, and so on. A registry maps table name to class, and `read_table_rows(client, database, CharacterSpellRow, "guid", 189)` returns `tuple[CharacterSpellRow, ...]`. `query_with_columns` becomes private (`_query_with_columns`). As shipped, the conversion stays in `SourceCharacter.from_tables` rather than in `db.read_table_rows`: a row-aware reader would make the database layer import the planner's row classes, inverting the layering. The tuple-of-tuples shape is no longer public.

**`SourceCharacter` gets a field per table.**

```python
@dataclass(frozen=True)
class SourceCharacter:
    summary: CharacterSummary
    character: CharactersRow
    spells: tuple[CharacterSpellRow, ...]
    auras: tuple[CharacterAuraRow, ...]
    items: tuple[ItemInstanceRow, ...]
    ...
```

A rule reads `source.spells`, not `source.character_child_rows_by_table["character_spell"]`. Tables the target may lack, such as `character_declinedname`, default to `()`.

**Packed fields stay with their rows.** `enchantments` and `abdata` are text columns holding a fixed-width list; their decode and encode functions live with the row class, so a rule receives a tuple and never the string.

**What the write path loses.** `render_insert` reads `values`: `None` renders as `NULL`, numbers render bare, strings render through `sql_text_literal`. `nullable_columns_by_table` disappears.

**Drift is tested, not hoped for.** A test asserts that every typed field on a row class is a real column in the source schema, and in the target schema wherever the target has that table; that every table the plan writes has a class; and that `SourceCharacter` names no table outside `PLANNED_TABLES`. Tables the target lacks, such as `character_declinedname`, are still typed on the source side. Adding a CMaNGOS column therefore forces a decision: type it or pass it through.

**Migration.** Phase 02 introduces `rows.py`, the row classes for one table group and the registry, and switches that group's reader. Each later phase moves another group, deleting its `int(...)` calls. The last phase removes the nullable-column query from `apply`. `./check.sh` stays green throughout, and the decision snapshot proves the values did not change.

## Design 03: one rule per module

The problem is that the deciding code is named after table shapes, not rules, and one rule — talents — is split across two modules. The fix is a package where each module owns one rule, a composition that states the order, and names that say what a thing is.

**The module map.**

| Today | Becomes | Owns |
| --- | --- | --- |
| `plan/command.py` | `plan/build.py` | the pipeline: check, read, gather, decide, build |
| `classify/entries.py` | `plan/decisions.py` | `RowDecision`, `FieldReset`, `PlanDecisions` and their merge |
| `classify/composition.py` | `rules/__init__.py` | the ordered list of rules, and the absent-table filter |
| `classify/talents.py` | `rules/talents.py` | learned talents are dropped and their rows leave the input |
| `classify/child_tables.py` | `rules/reference_rows.py` | a row with one reference column is kept, mapped or dropped |
| `classify/character_row.py` | `rules/character_row.py` | the character row's resets, its reference column and the hearth |
| `classify/items.py` | `rules/items.py` | items, bags, enchantments and their dependants |
| `classify/pets.py` | `rules/pets.py` | pets, their children and the action bar |
| `classify/actions.py` | `rules/actions.py` | action buttons and the spells and items they point at |
| `classify/cooldowns.py` | `rules/cooldowns.py` | cooldowns are never carried |
| `classify/kept_tables.py` | `rules/unchanged.py` | tables copied without a reference rule |
| `classify/referenced.py` | `content/used_ids.py` | the world IDs the character points at |
| `plan/reference.py` | `content/catalog.py`, `content/read.py`, `content/resolve.py` | see below |
| `apply/command.py` | `apply/copy.py` | one apply run |

`plan/reference.py` splits along the seam the survey found: `catalog.py` holds the data types and merging, `read.py` reads DBC files and world tables, `resolve.py` turns one ID into a kept, mapped or dropped reference.

**One rule, one owner: talents.** The current shape decides talent rows in `talents.py` and also removes them in `child_tables.py`, so the rule cannot be changed in one place. The new shape makes the split the rule's output:

```python
talents = split_talents(source.spells, source.auras, talent_spells, source_content)
remaining_source = replace(source, spells=talents.remaining, auras=talents.remaining_auras)
```

`split_talents` returns the decisions for the talent rows *and* the rows left for `rules/reference_rows.py`. The composition uses `remaining_source`, so no other module needs to know that talents exist. `dataclasses.replace` on the frozen `SourceCharacter` keeps this a pure value change.

**Names.** The rule is: a module is named for the rule or the job it owns, a type for what it is, a function for what it returns.

| Today | Becomes | Reason |
| --- | --- | --- |
| `command.py` | `build.py`, `copy.py` | says what the module does |
| `entries.py` | `decisions.py` | it holds decisions |
| `Classification` | `PlanDecisions` | it is the set of decisions |
| `model.py` | `plan.py` | it holds the plan the report describes |
| `PlanEntry` | removed | report lines are derived from decisions; `FieldReset` covers resets |
| `Resolution` | `ReferenceDecision` | a decision, with an optional target ID |
| `ReferenceIndex` | `ContentCatalog` | the content a stack knows |
| `CategoryReferences` | `ContentCategory` | one category of that content |
| `child_tables.py` | `rules/reference_rows.py` | the rule, not the table shape |
| `referenced.py` | `content/used_ids.py` | the content the character points at, not "things referenced" |
| `kept_tables.py` | `rules/unchanged.py` | the rule, not the count |
| `classify_character` | `decide_character` | it returns decisions |
| `classify_items` etc. | `decide_items` etc. | same |

If "catalog" does not read well in the code, the fallback is `ContentIndex`; the important part is that the name says *content that exists*, not *a reference*.

**Tests mirror the rules.** `tests/plan/rules/test_talents.py` sits beside `rules/talents.py`; `test_classify.py` splits into one file per rule. Moving tests is mechanical, so it happens in the same phase as the file move, never mixed with a behaviour change.

**Migration.** Three phases, not one. First move modules and rename types with re-exports so imports keep working. Then split `reference.py` and move tests. Then dissolve the talent filter and delete `PlanEntry` once the report renders decisions. Each phase is a diff about naming, not behaviour.

## Design 04: the pipeline-shaped build

The problem is one 49-line body with eighteen calls: checks, reads, two catalog builds, schema reads and the decision all in one sequence, with the account check sitting between two catalog builds because it was added later. The fix is one named step per kind of work, and a top function whose body reads as the pipeline.

**The steps.**

| Step | Takes | Returns | Can fail because |
| --- | --- | --- | --- |
| `require_stacks_usable` | config, both clients | — | config invalid, schema or DBC version mismatch |
| `read_subject` | config, source client, name | `PlanSubject` | no character, two characters match |
| `require_eligible` | subject | — | level, race, class, online |
| `require_target_ready` | target client, name, account | `TargetAccount` | no account, name taken |
| `gather_content` | config, clients, subject, account | `PlanContent` | a read fails |
| `decide_character` | subject, content | `PlanDecisions` | a rule rejects its input |
| `assemble_plan` | subject, account, content, decisions | `CharacterPlan` | — |

Two new value types carry the work between steps, so no step reaches back into config or clients for something a previous step already read:

```python
@dataclass(frozen=True)
class PlanSubject:
    character: CharacterSummary

@dataclass(frozen=True)
class PlanContent:
    source_catalog: ContentCatalog
    target_catalog: ContentCatalog
    character_row_target: CharacterRowTarget
    talent_spells: frozenset[int]
    target_tables: dict[str, str]
    used_world_ids: dict[str, frozenset[int]]
    used_world_names: dict[str, dict[int, str]]
```

**The body.**

```python
def build_plan(config, character_name, account_name, source_client, target_client) -> CharacterPlan:
    require_stacks_usable(config, source_client, target_client)
    subject = read_subject(config, source_client, character_name)
    require_eligible(subject)
    account = require_target_ready(target_client, config, character_name, account_name)
    content = gather_content(config, source_client, target_client, subject)
    decisions = decide_character(subject, content)
    return assemble_plan(subject, account, content, decisions)


def plan(config, character_name, account_name, report_path) -> PlanSummary:
    require_free_report_path(report_path)
    with open_stack_clients(config) as (source_client, target_client):
        character_plan = build_plan(config, character_name, account_name, source_client, target_client)
    write_report_file(report_path, render_report(character_plan))
    return summarise_character_plan(character_plan, report_path)
```

`apply` keeps calling `build_plan` unchanged — that is the point of extracting it — and adds its own steps around it: `require_reviewed_report`, `require_realms_stopped`, `require_transactional_engines`, dump, identifiers, write.

**Ordering is the design, so it is stated once.** Cheap checks first (config, stacks, character, eligibility, account, name), expensive reads second (child rows, world names, catalogs, schema, start location, talents), decisions last. That is today's behaviour, now visible as the order of the body instead of inferred from line numbers.

**Failures name their subject, not their line.** Each step raises the message its subject deserves — "no character named 'Roshkosh'", "the target characters database has no such table" — and nothing wraps those messages in generic context, because exit code 3 must report the first problem, not a chain. The step is still identifiable: it is the function in the traceback, and the design's test calls each step with a failing input to pin its message.

**What moves out.** `read_subject` keeps the level/race/class/online check; `gather_content` keeps the two catalog builds, the used-ID scan, the target schema, the start location and the talent list; `assemble_plan` keeps the report-only lists (`dropped_tables`, `not_transferred`), which are display decisions, not copy decisions. `build.py` is then a list of calls a reader can follow without opening a helper.

## Design 05: direction-specific wording

The problem is in `plan/model.py`: the shared plan types sit beside `DROPPED_TABLES` and `NOT_TRANSFERRED_CATEGORIES`, whose reasons speak for one pair — "usually on a TBC map that Classic does not have", "TBC instance bindings". Epic 02 (Classic → TBC) would inherit those sentences and make them false, and the fix would be an edit to a shared file, which is exactly where a wrong reason is easy to miss.

The fix is to separate the *types* from the *wording of a pair*.

**The types stay shared.** `DroppedTable`, `NotTransferredCategory`, `CharacterPlan` and the rest of `model.py` are pair-agnostic: they describe what a report says, not what is true for TBC.

**The wording moves to a direction.** One module per pair:

```python
# plan/directions/tbc_to_classic.py
SOURCE_EXPANSION = "tbc"
TARGET_EXPANSION = "classic"

DROPPED_TABLES = (
    DroppedTable("corpse", "usually on a TBC map that Classic does not have"),
    DroppedTable("character_instance", "TBC instance bindings"),
    ...
)

NOT_TRANSFERRED = (
    NotTransferredCategory("Guild and arena", "..."),
    ...
)
```

`plan/directions/__init__.py` holds the registry and the one lookup:

```python
def direction_for(source_expansion: str, target_expansion: str) -> TransferDirection:
    """Return the wording and table lists for one pair, or refuse a pair nobody wrote."""
```

A pair with no module raises `ConfigError` naming both expansions. That is unreachable for a configured-stack mismatch — stack validation catches that first — but it means epic 02 adds a module rather than editing this one, and the failure is explicit if it forgets.

**What stays generic.** Two reasons are facts about the target schema, not about the pair: "the target characters database has no such table" (`tables_missing_from_target`) and the Titles entry added when the target lacks `knownTitles` (`not_transferred_categories`). They stay as builders in `plan/build.py`, next to `assemble_plan`, because any direction produces them.

The same reading applies to `character_declinedname`: Classic has no such table, so its rows are dropped by the absent-table rule. That is a target-schema fact and stays generic; it is not a reason that speaks for a pair, and it does not move to the direction module.

**How the report gets its lists.** `assemble_plan` receives the direction and combines:

```python
dropped_tables = direction.dropped_tables + tables_missing_from_target(PLANNED_TABLES, content.target_tables)
not_transferred = direction.not_transferred + titles_if_missing(content.character_row_target.columns)
```

The report text does not change for TBC → Classic: the same strings arrive from a different place, which is why the decision snapshot and a report comparison will not move.

**The test.** `tests/plan/directions/test_tbc_to_classic.py` pins each reason once. A second test asserts `plan/model.py` contains no expansion name, which is the mechanical version of requirement 5 and turns "keep the model neutral" from an intention into a check.

## Design 06: docstrings

The problem is that the reasoning lives in commit messages and report notes, and nowhere a maintainer opens first. The first answer was a fixed shape for a module docstring: a question, the rule, then an `Invariant:` line. It did not survive review. The question restated the paragraph under it, and the invariant could not carry both the rule and what a change must not break, so the sentences read as unclear.

**Module docstrings are gone.** No module carries one. The reasoning lives in `docs/architecture.md` and in the module and function names, which state the rule or the value they own.

**Function docstrings stay one line.** `"""Return the item rows whose bag survived."""` — the name says what, the docstring says which. A function that needs a paragraph is a function that wants splitting, and dropping the module-level prose makes that visible.

**Comments earn their place by stating a fact the code cannot.** The two live examples stay: TBC stores a random property's enchants in slots 8–10 while Classic uses 3–5, and a non-NULL `deleteDate` makes the core delete the character at startup. A comment that explains *what* the next line does is deleted.

**The division of labour.** `docs/architecture.md` (Design 08) owns the walk from `SELECT` to `INSERT` and the rules that are easy to miss; the code carries no narrative of its own. If the page and the code disagree about a rule, one of them is wrong, and the page is the one a reviewer reads end to end.

**No test enforces the prose.** A test can check that a sentence exists; it cannot check that it is true. With module docstrings gone, the check is the reviewer reading `docs/architecture.md` beside a diff that changes a rule.

## Design 07: the standard-library-only decision

**Decision: the tool stays standard-library only.** The rule is kept, and the cost is written down where it is enforced.

**What the rule buys.** `pyproject.toml` declares no dependencies, so an install needs no network once Python is present, and an admin can run the tool on a server that has no package index. The MySQL client is already required for the backup dump, so shelling out for queries adds no new prerequisite.

**What it costs, concretely.**

- No parameter binding: every value is rendered into SQL text, a string through `sql_text_literal`, a number bare.
- No typed cursor: the batch client prints text, which is why `rows.py` exists and why `NULL` has to be recognised from a token.
- Batch parsing quirks: tabs and newlines inside a value are escaped by the client and unescaped by `_unescape_batch_value`, which has its own tests.
- Transactions are sent as one script on stdin rather than through a connection object; the server still rolls back if the script fails or the client dies mid-send.

**Where it is recorded.** `docs/architecture.md` carries the decision and the reasons above under the heading "Why there is no database driver"; `pyproject.toml` keeps the empty dependency list as the enforcement point without repeating the argument.

**What would reopen it.** Epic 05, when Windows and macOS support lands and the client binary becomes the awkward part of the install; or a rule that needs real parameter binding; or a row class that cannot be typed from the schema. None of those is true today, and guessing them now would turn a decision into a wish.

**What it means for this story.** Requirement 2's row classes do the typing work the driver would have done, and the write path shrinks rather than grows. No data-layer swap happens here.

## Design 08: `docs/architecture.md`

The problem is that the only page in `docs/` is about Markdown formatting, so the knowledge that makes the pipeline readable lives in commit messages and in this story's analysis. The fix is one page with a fixed walk, written so a maintainer who has never run the tool can follow a row.

**The outline.**

1. **What the tool does** — one paragraph, the three commands, and the one-way copy.
2. **The pipeline at a glance** — where `validate`, `plan` and `apply` start, and which module each stage owns, as a small diagram.
3. **One row, end to end** — a real `character_spell` row for Adrenaline Rush, followed from its `SELECT` to its `INSERT`: the SQL that reads it, the typed row it becomes, the decision it gets, the report line it produces, and the `INSERT` it does *not* produce. Each shape is named where it appears.
4. **The decision model** — `RowDecision`, `FieldReset`, and the rule that a report line, a count and a written row are three renderings of one decision.
5. **The rules that are easy to miss** — a short list, one sentence each: a dropped bag takes its contents; a dropped pet takes its spells and auras; an item's dependants follow the item; a table the target lacks is dropped whole; a malformed packed field is handled one stated way.
6. **Resolving a reference** — same ID and matching names keeps, a unique target name maps, everything else drops; and why a shared name is never guessed.
7. **Safety rails** — the source is never written; `apply` re-plans and compares the report before touching the database; the realm must be silent; a full dump precedes one transaction; exit codes 0, 2 and 3.
8. **Why no database driver** — the decision from Design 07, with its cost.
9. **Where things live** — the module map from Design 03, one line per package.

**What the page is not.** It is not a tutorial for admins (the README covers commands), and it is not a restatement of the code: it walks one row and names the rules, which is why the modules need no docstring to say it again.

**How it is checked.** The acceptance line is a reading test: someone who has not seen the code follows one row from `SELECT` to `INSERT` without opening a module. Each of the three cascade rules and the malformed-field policy must appear as its own sentence, so `grep` in review can confirm them.

**When it is written.** Last, after the code has its final shape. Writing it earlier would describe a design that the phases then move; writing it last means it describes what shipped.

## Design 09: dead code

Two helpers are dead: `_source_reference_index` and `_target_reference_index` in `plan/command.py`. `build_character_plan` inlines the same logic, so nothing calls them outside a test that mocks them. `grep` finds them in exactly three places: their definitions, and two `mock.patch.multiple` entries whose return values are never read. The test therefore proves that two functions can be replaced by mocks, not that anything uses them.

**Delete rather than wire.** Wiring them would be a tidy-up that removes duplication today, but Design 04 splits the build into `gather_content`, where the code appears once by construction. Keeping one implementation in the place the pipeline names is better than keeping one in a helper the pipeline has to remember to call.

**The change is small and ordered.** Remove the two functions; remove their two entries and the two `.return_value` assignments from `tests/test_plan.py`; run `./check.sh`. Nothing else references them, so the suite is the proof.

**The rule that prevents a return.** A helper is added when a caller exists, not before. A mock in a test is not a caller; if a function can be deleted without a test failing for a *behavioural* reason, it was never part of the behaviour.

## Data and interfaces

The story adds these types; everything else keeps its shape.

| Type | Lives in | Holds |
| --- | --- | --- |
| `RowDecision`, `FieldReset`, `PlanDecisions` | `plan/decisions.py` | one record per source row, its field resets, and their merge |
| `TableRow`, `Value` | `rows.py` (top level) | a complete row's values, typed from the schema |
| `CharactersRow`, `ItemInstanceRow`, … | `plan/rows/` | one class per copied table, typed fields plus pass-through values |
| `ContentCatalog`, `ContentCategory` | `plan/content/catalog.py` | the content each stack knows |
| `ReferenceDecision` | `plan/content/resolve.py` | kept, mapped or dropped, with an optional target ID |
| `PlanSubject`, `PlanContent` | `plan/build.py` | what the build reads, step by step |
| `TransferDirection` | `plan/directions/` | one pair's table lists and report reasons |

## Migration and compatibility

The refactor lands incrementally, and the adapter is what keeps every phase green:

- `PlanDecisions` grows beside the old `Classification`, which gains a `from_decisions()` constructor. The report, the writer and the summary keep consuming the old shape while the rules move, one group per phase.
- The adapter is deleted in the phase that removes the last old producer, not before.
- **Compatibility:** the report text may change, so no report is expected to outlive the copy it describes. `apply`'s within-run comparison is the only contract, and it does not move. The command line, the config file, the exit codes and the database schema do not change.
- **Direction compatibility:** epic 02 adds a module under `plan/directions/` rather than editing the TBC → Classic reasons, because Design 05 removed the shared wording that would have made the edit easy and wrong.

## Risks

The story is wide but meant to be behaviour-neutral, so the risks are about proving neutrality rather than about building something new. Ordered by how much damage the failure would do.

| Risk | How it happens | Mitigation | What is left |
| --- | --- | --- | --- |
| A decision changes and nobody notices | A rule is rewritten while its module moves; the suite still passes because the test moved with it | The decision snapshot over a fixture that exercises every rule, compared at every phase | A change the snapshot does not record — report order and wording, which are allowed to move |
| The snapshot is wrong or late | It is captured after the first change, or the fixture misses a rule | Capture before phase 01 and check that every rule module contributes a decision; review the golden file like code | A rule that no fixture reaches; the end-of-story live counts are the backstop |
| Tests are weakened while moving | Splitting `test_classify.py` drops an assertion or a whole method | Move-only commits: the test bodies are identical, and the reviewer diffs the bodies, not the file paths | Review attention |
| Row classes drift from the schema | CMaNGOS adds a column; the class does not know it | The drift test forces a choice: type it or pass it through; pass-through is the default, so nothing is silently dropped | A column whose type changes without changing its name |
| A value converts differently | `DECIMAL`, a zero date, a binary column, or the literal string `"NULL"` | Convert from the schema, never from the text; edge-value tests per type; the snapshot compares written values | The `"NULL"` ambiguity, recorded and unchanged |
| The write path changes late | Removing `nullable_columns_by_table` alters SQL generation in phase 05 | `render_insert` tests pin the SQL for `None`, numbers and strings before the parameter is removed | The live `apply`, which is only exercised by a real copy |
| A phase cannot stay green | The row classes and the talent split touch too much at once | The increment is a phase; if it cannot be green, it was two phases. The adapter (`from_decisions`) exists for exactly this | Slower progress |
| The architecture page drifts | It is written from the plan instead of the code | Write it last, from the final modules, with the survey as the draft | Reader trust |

**The one control that matters most.** If only one thing is funded, it is the snapshot: it is the only check that compares *decisions* rather than shapes, and it survives every rename, move and docstring. Everything else in the table protects the snapshot's ability to be trusted.

**Not a risk.** The re-plan-and-compare behaviour of `apply` is untouched by this story, so a stale report is refused exactly as it is today; the story changes neither the guard nor its message.

## Test strategy

Five layers, each answering a different question. Nothing here needs a database except the live check, which is a command a phase runs, not a test.

| Layer | Question it answers | Where |
| --- | --- | --- |
| Rule tests | Does this rule still decide the same way? | `tests/plan/rules/test_<rule>.py` |
| Decision snapshot | Do all the rules together still produce the same plan? | `tests/snapshots/test_decision_snapshot.py` over the fixture character |
| Drift test | Does every row class match the schemas it reads? | `tests/test_rows.py`, `tests/test_row_classes.py` |
| Step tests | Does each pipeline step fail for the right reason? | `tests/plan/test_build.py` |
| Render and SQL tests | Do the report and the `INSERT`s still say the same thing? | `tests/plan/test_report.py`, `tests/apply/test_write.py` |

**The snapshot.** A single golden file holds, per table, the four counts and a digest of the sorted written rows — table name, column names and values. A fixture character that exercises every rule is built in test code; the golden file is generated from that fixture once, before phase 01, and committed. Every phase compares to it, with no database, DBC file or configuration. Determinism makes this possible today: every list is already sorted, so the digest is stable.

**What the snapshot deliberately ignores.** Report wording, section order and docstrings. Those are allowed to move, and pinning them would turn this story into a text-maintenance exercise. The exit is requirement 10: same decisions, not same bytes.

**What it deliberately keeps.** The written values, including `None`, because the typed-row phase could change a value without changing a decision — a `"NULL"` string becoming `None`, for instance, must show as no change at all.

**Rule tests may still pin note text.** A test that asserts the sentence a rule writes is welcome while the wording is stable; when a note is reworded, its expected string changes in the same change. The snapshot does not record wording, so it cannot object, and the reviewer sees the wording move on its own line.

**Moves stay moves.** Splitting `test_classify.py` and moving modules into packages happen in commits that change no assertion. A reviewer can then see whether a later change broke a behaviour or merely relocated the evidence, and the requirement that no test is deleted keeps a module from shrinking its coverage on the way out.

**The live character is a hand check, not a test.** Roshkosh changes daily, so no test may depend on the character's current state. At the end of the story, one `plan` run compares the summary with the recorded baseline (1095 kept, 59 mapped, 13 reset, 1095 rows written; the hearth row counts as kept from phase 02 on); a difference means the fixture missed a rule, and the fixture grows.

**Not in scope for testing.** A full `apply` against a database in CI; a coverage target; a new test framework. The `apply` path keeps its existing unit tests and its one real-copy verification from story 03.
