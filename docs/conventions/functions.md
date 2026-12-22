# Functions and helpers conventions

## Contents

- [Functions and helpers](#functions-and-helpers)
- [Calls](#calls)

## Functions and helpers

- **Prefer many small, single-purpose functions to a few large ones.** When a function takes on more than one job, split it by job; a named helper is easier to read, test and change than the same lines buried in a longer function.
- **Keep a function at one level of detail.** An orchestrating function should read as a short list of named steps, each done by a helper; mixing steps with their details makes the reader switch scales.
- **Give a step a name when it needs an explanation.** If a block, loop, or expression takes a comment to be understood, extract it as a helper named after that purpose; the name then travels to every call.
- **Extract a helper only when the call reads better than the code.** Do not wrap one expression in a helper that needs many arguments, discards its result, or must be read next to its body to make sense.
- **Give each behaviour its own function instead of a boolean flag.** A flag parameter hides two paths behind one name and leaves callers passing an unexplained `True` or `False`; a named function says which behaviour is chosen.
- **Give a shared rule one home.** When two places test the same condition or split the same data, extract one helper both call so a later change has one place to land.
- **Prefer early returns to nested branches.** Answer each special case first with `return` or `continue`, so the main path stays flat and a reader can stop once the answer is known.
- **Keep one idea per statement.** Packing several transformations, lookups or formatting steps into one expression makes the reader unpack it; use an intermediate name or a helper so each step is visible in order.
- **Use a comprehension only while it stays readable.** One `for` and a simple filter is fine; several clauses or a long wrapped expression belongs in a named helper or a short loop.

## Calls

- **Pass data by keyword when a call takes several fields or values of the same type.** Named arguments say what each value is and stop two values of one type being swapped.
