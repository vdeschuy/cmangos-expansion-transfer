# Checklist: make the copy pipeline readable

Tick a line only when the result is true and the check script is green. This list mirrors the acceptance checks in `functional.md`; when one changes, change both. The requirement number is in brackets.

## One decision per row

- [x] Every copied row appears in the plan exactly once, either written or itemised (1).
- [x] The four summary counts and the written rows come from the same decisions, and a test fails when they disagree (1).
- [x] A cleared enchantment is reported by the target's slot number, not the source's (1).

## Typed values

- [x] A number arrives as a number and a missing value as no value in the rules that use them; no rule converts a value it was given (2).
- [x] Every copied table has one row type named for it, and no rule selects a table by name (2).
- [x] The write path renders a missing value as `NULL` and contains no comparison against the word `NULL` (2).
- [x] Packed lists are decoded when read and encoded when written, in one place each (2).

## Rules and modules

- [x] The talent rule is changed by editing one module and one test (3).
- [x] Reading reference data and deciding a reference are separate modules, each with its own test file (3).

## The build

- [x] The plan build's body is a sequence of calls, and a failure names the step it came from (4).
- [x] The shared dropped-table list contains no expansion-specific reason (5).

## Names and documents

- [x] Every module docstring states its question and its invariant, and the misleading names are gone (6).
- [x] The standard-library decision is recorded and names one of the two outcomes (7).
- [x] One page follows a row from its query to its written statement and states the bag, pet and malformed-field rules (8).

## Cleanup and safety

- [x] The unused helpers and their tests are gone, and no test is left whose assertion cannot fail (9).
- [x] The recorded decision snapshot still matches; the check script passes; no new per-table round trip appears; the cached typing read is the accepted exception (10).
