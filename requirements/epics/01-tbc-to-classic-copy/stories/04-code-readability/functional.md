# Functional analysis: Make the copy pipeline readable

## Context

Stories 01 to 03 built the copy one rule at a time: read a character, decide what each row becomes, report it, then write it. Every rule was reviewed and tested on its own, and the result works. What did not grow with the rules is the reader's path through them: the rules sit in small modules that all look different, a row is held as text keyed by column name with no type, the result of deciding a row carries three different things merged by three different rules, and no document walks a row from the database to the written character.

This story makes the existing pipeline legible without changing what it does. A maintainer should be able to open one module, see the rule it owns and the test that pins it, and a maintainer new to the tool should be able to read one page that walks a source row to the row the copy writes. No copy behaves differently afterwards: every source row keeps its decision and its target values, and every existing test still passes.

## Users and actors

- **The admin** runs a copy, reviews the report and applies it. They never read the code, but they depend on the report meaning the same thing after the code beneath it is reorganised.
- **The maintainer** adds the next direction or fixes a rule. They need to find the one module that owns a rule, see the test that pins it, and know that changing one rule does not change another. They meet the code first as a diff to review, so the diff has to show which rule moved and which behaviour did not.

The admin is the user of the tool; the maintainer is the user of the code. This story serves the maintainer and leaves the admin's experience unchanged.

## Current behaviour

The tool does its job. `validate` checks the configuration, both database schemas and both DBC sets. `plan` reads one character, decides what every row becomes and writes a Markdown report. `apply` rebuilds that plan, refuses unless the rebuilt text matches the reviewed file byte for byte, backs up the target characters database and writes the character in one transaction. Nothing but the report passes between the two commands, and the report is deterministic.

The difficulty is not in any single rule. It is in what a reader must hold in their head to be sure of one rule. Reading the program from its entry point downwards found eight places where that happens.

**A rule can be enforced in two places.** Learned talents are the clearest case. One step removes talent spells from the spell rows before anything decides about them, and a second step walks the same rows again and records the drop. Two mechanisms, one rule. To answer "can a talent slip through?", a reader has to find both, and one of them works by deleting input rather than by deciding about it.

**One row's fate is recorded three times.** An Adrenaline Rush row can produce a line in the report, a count in a per-table tally, and a set of values to write. The rule that ties them together — every kept row has a count, every mapped row has a row to write — exists only in prose. The terminal summary shows the cost directly: the kept count comes from the tally, the other three counts from the report lines.

**A field change is recorded twice.** When an item is adjusted, its values are changed in place and the same changes are described again in separate fields kept for the report; one changed column is not described at all and is re-read from the source to decide whether to mention it. The character row has a fixed list of resets beside a hand-written list of sentences, and nothing checks that they agree. Add a reset without a sentence and the report stays silent — the one failure the report exists to prevent.

**Every value is text.** Rows arrive with every column as text, numbers included, and a missing value arrives as the word `NULL`. Each rule converts what it needs as it goes, the write path carries a workaround for that word, and a packed list such as an item's enchantments is taken apart as text, edited by position, and joined again.

**One module does five jobs.** The module that resolves references also reads two kinds of reference data, merges them, and defines the vocabulary of kept, mapped, dropped and reset.

**The plan build is one function.** It validates both stacks, reads the character, builds two reference catalogues, checks the target account and name, reads the target schema and start location, loads the talent list and decides every row. Its body does not read as a pipeline: the account check sits between the two catalogue builds because it was added later.

**Some code exists twice, and only one copy runs.** Two helpers repeat, line for line, logic that the plan build also contains. Nothing calls them and no test covers them, so a reader has to work out which copy is live.

**No page follows a row.** The knowledge needed to read the pipeline is scattered: which shape a row has at each step, why an item cannot be decided before its bags are known, why a dropped pet takes its spells with it. The project documents its formatting and nothing else.

None of this changes what the tool does: the report is deterministic, the copy has been run against the live databases and verified in game, and the 299 tests pass. What it changes is the cost of being sure.

## Desired behaviour

Seven changes, all behaviour-preserving. For each, the problem is in the section above; this one says what a reader should see afterwards.

**One decision per row, and everything else derived from it.** A source row stops producing a report line here, a count there and a set of values somewhere else. It produces one record that states its table, its decision, its target values and its note. The report line, the count and the written statement become three renderings of that record, so they cannot disagree. The terminal summary reads from one list. A dropped row is present in the plan as a decision, so "dropped" is something the plan says rather than something a reader infers from absence. Adding an eighth rule means adding one decision, not three parallel outputs. A reset names the field in the target's terms: the slot the target has, not the one the source had.

**Typed rows.** When a row is read, every column is converted once, using the type the database declares. After that a level is a number, a missing value is no value rather than the word `NULL`, and a rule that compares or formats a value does not convert it first. Each copied table has one row type named for the table, with typed fields where the rules use them and the remaining columns carried through untouched. Packed lists, such as an item's enchantments and a pet's action bar, are decoded once into numbers and encoded once when written. The write path loses its workaround for the word `NULL`.

**One module per rule.** Learned talents become a single rule: one module decides the drop and one test pins it, instead of a filter in one module and a decision in another. The module that resolves references splits into reading reference data and deciding what happens to one reference. Reading a module tells the maintainer which rule it owns; deleting it would tell them what breaks.

**A build that reads as a pipeline.** The plan build becomes named steps: check the configuration, check the stacks, read the character, gather reference data, decide every row, build the plan. Its body becomes a sequence of calls, and a failure names the step it came from. The account check stops sitting between two catalogue builds.

**Direction-specific wording leaves the shared model.** "TBC instance bindings" and the other pair-specific reasons move to the direction that owns them. A new direction adds its own reasons without editing a shared list that speaks for another pair.

**Names that carry the design.** Names state the rule or the value: a module is named for the rule it owns, a type for what it is, a function for what it returns. The misleading names listed in the technical analysis are replaced. The reasoning that module docstrings once carried lives on the architecture page, so it survives the next refactor.

**A page that walks a row.** One page in the project's documentation follows a source row from the query that reads it to the statement that writes it, names each shape the row takes (text, decision, SQL), and states the rules that are easy to miss: a dropped bag takes its contents, a dropped pet takes its spells, and a malformed packed field is handled one stated way. It is the home of the narrative, so the code carries none of it.

The standard-library-only constraint is either confirmed or dropped, and the answer is recorded in the architecture page, so the next contributor does not reopen it by accident.

What must not change:

- The decisions stay the same: for the same source and target data, every source row keeps its decision and its target values. The report may be reordered and reworded, but it still itemises every keep, map, drop and reset.
- Every existing test still passes, and no test is deleted to make a change pass.
- The source database is never written, `apply` keeps its guarantees (re-plan, byte comparison, stopped target realm, full backup, one transaction), and the exit codes stay 0, 2 and 3.

## Requirements

Each requirement names the change and, in brackets, how a reviewer can tell it happened.

1. **One decision per source row.** Every row the plan touches produces one record holding its table, its decision, its target values and its note. The report lines, the four counts and the write plan are built from those records and from nothing else. A reset names the field in the target's terms, not the source's. [No classifier returns a separate report, tally and value list; a test asserts every row is either written or itemised; a cleared enchantment is reported by the slot the target uses.]
2. **Typed values at the boundary.** Each row is converted once, when it is read, using the column types the schema declares. Every copied table has one row type named for the table, with typed fields for the columns the rules use and the remaining columns carried through for the write; no rule selects a table by name. No rule converts a value it was given. Packed lists become number sequences at the boundary and are encoded once when written. [The `NULL` workaround is gone from the write path; no rule parses a value it was given; a test round-trips a missing value and a number.]
3. **One rule, one module, one test.** Every keep, map, drop and reset rule lives in exactly one module named for the rule, with the test that pins it beside it. Learned talents become one rule instead of a filter plus a decision, and reading reference data is separated from deciding a reference. [The talent rule can be changed by editing one module and one test; every rule module has a peer test module.]
4. **The plan build reads as a pipeline.** The plan build becomes named steps — check the configuration, check the stacks, read the character, gather reference data, decide, build the plan — and its body becomes a sequence of calls. [The top-level step contains no branching logic, and a failure names the step it came from.]
5. **Direction-specific wording leaves the shared model.** Pair-specific explanations move to the direction that owns them. [No expansion name appears in the shared dropped-table list, and a new direction adds its reasons without editing that list.]
6. **Names carry the design.** Modules, types and functions are named for the rule they own or the value they return, and the misleading names listed in the technical analysis are replaced. The reasoning that module docstrings once carried lives on the architecture page. [No module carries a docstring, and the listed names no longer exist.]
7. **The standard-library-only constraint is decided and recorded.** Either it stays, with its cost written down, or it is dropped and the replacement named. [The decision is written in `docs/architecture.md` and names which of the two outcomes was chosen.]
8. **One page walks a row.** A page in the project's documentation follows a source row from the query that reads it to the statement that writes it, names each shape it takes, names the decision point, and states the cascade rules and the malformed-field policy. [A reader can follow one row end to end on that page without opening the code; the dropped-bag, dropped-pet and malformed-field rules each appear as a sentence.]
9. **Dead code is removed.** Helpers no caller uses are deleted, any test that only covered them goes with them, and a test whose assertion cannot fail is removed or strengthened. [The unused helpers are gone with nothing referring to them; the backup test that could not fail is fixed.]
10. **The decisions stay the same.** For the same source and target data, every source row keeps its decision and its target values; the report may be reordered and reworded. [A snapshot of today's decisions is recorded before the first change, and each phase is compared against it: same counts per table, same target values, not the same report bytes.] The source is never written, `apply`'s guarantees and exit codes 0, 2 and 3 are untouched, and no change adds a per-table database round trip. The one schema read that typing needs is cached per stack; it adds one query to `plan`, which had no column read before, and `apply` is net zero because its nullable read is gone. That single read is the accepted exception.

## Out of scope

- **New behaviour.** No new command, option, config key, expansion direction or copy rule. The decisions, the report content and the write path stay as they are; only their shape changes.
- **A database driver.** Requirement 7 may drop the standard-library constraint, but this story only records the answer. Replacing the MySQL command-line client with a Python driver is a later story.
- **Performance work.** The work spent adjusting items that are already dropped, and the separate maximum-identifier reads, stay. Requirement 10 only forbids adding a new round trip.
- **The two commands' contract.** `apply` keeps its re-plan, byte comparison, realm probe, backup and single transaction. No receipt, no rollback command, no change to the exit codes.
- **Report content.** The report may be reordered and reworded, but nothing is added to or removed from what it itemises.
- **Tests as a deliverable.** No coverage target and no new test framework. Tests move with the code they pin, and expected strings change with the wording.
- **Schema and configuration.** No target schema change, no new config key, and no rename of the command-line command.

## Acceptance checks

- [x] A fixed source and target produce a plan in which every copied row is either written or itemised, exactly once (1).
- [x] The four summary counts and the written rows come from the same decisions, and a test fails if they disagree (1).
- [x] A cleared enchantment is reported by the target's slot number, not the source's (1).
- [x] A number arrives as a number and a missing value as no value in the rules that use them, and no rule converts a value it was given (2).
- [x] Every copied table has one row type named for it, and no rule selects a table by name (2).
- [x] The write path renders a missing value as `NULL` and contains no comparison against the word `NULL` (2).
- [x] Packed lists are decoded when read and encoded when written, in one place each (2).
- [x] The talent rule is changed by editing one module and one test (3).
- [x] Reading reference data and deciding a reference are separate modules, each with its own test file (3).
- [x] The plan build's body is a sequence of calls, and a failure names the step it came from (4).
- [x] The shared dropped-table list contains no expansion-specific reason (5).
- [x] No module carries a docstring, and the misleading names are gone (6).
- [x] The standard-library decision is recorded and names one of the two outcomes (7).
- [x] One page follows a row from its query to its written statement and states the bag, pet and malformed-field rules (8).
- [x] The unused helpers and their tests are gone, and no test is left whose assertion cannot fail (9).
- [x] The recorded decision snapshot still matches; the check script passes; no new per-table round trip appears; the typing read is cached and `apply` is net zero (10).
