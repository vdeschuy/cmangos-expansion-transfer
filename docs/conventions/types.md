# Types and data conventions

## Contents

- [Types and data](#types-and-data)

## Types and data

- **Annotate every function's parameters and return, and every field that holds state.** Those annotations say what goes in and what comes out, so the reader does not have to infer the types from the body.
- **Name the shape of a container, element types included.** Write `tuple[str, ...]` and `dict[int, list[str]]`, and use built-in generics (`list[int]`, not `typing.List`); a bare `list` or `dict` hides what is inside.
- **Say what a value may be with `| None` and `|` unions.** An implicit optional or an `Any` leaves the reader guessing; a union lists every allowed shape in the annotation.
- **Prefer abstract container types in signatures.** `Iterable`, `Sequence` and `Mapping` accept lists, tuples or dicts; use a concrete type only when the algorithm needs it.
- **Use a frozen dataclass for a record whose fields travel together.** A named immutable record replaces positional tuples and string-keyed dicts, so each field has a name and cannot change by accident.
- **Use an enum for a closed set of named values.** An enum keeps the set in one place and rejects a mistyped member immediately; raw strings and ints let any value through.
- **Name a repeated type with a type alias.** When the same union or mapping appears in many signatures, an alias gives it one name to read and change.
