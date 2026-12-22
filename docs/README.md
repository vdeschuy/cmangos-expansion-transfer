# Conventions

Read the relevant topic before changing code. Add every new topic to the table.

| Topic | Covers |
| --- | --- |
| [Cleanup](conventions/cleanup.md) | Delete what a change makes unused |
| [Comments and docstrings](conventions/comments.md) | Comments explain intent and reasons, inline comments when a helper is impractical, true comments, docstrings state the contract |
| [Formatting](conventions/formatting.md) | Markdown line breaks, code line length |
| [Functions and helpers](conventions/functions.md) | Small single-purpose functions, one level of detail, named steps, extracting only when clearer, no boolean flag parameters, one home for shared rules, early returns, one idea per statement, readable comprehensions, keyword arguments |
| [Naming](conventions/naming.md) | Identifiers reveal intent, one word per thing, spelled-out words, scope-based length, standard Python name shapes, no type in name, named meaningful literals |
| [Ordering](conventions/ordering.md) | Constants at the top, classes before their functions, public before private, helpers in call order |
| [Packages](conventions/packages.md) | Public names exported from the package root and listed in `__all__`; inside a package, import submodules directly; group files by concept; one behaviour per module; one-way dependencies |
| [Testing](conventions/testing.md) | Test tree mirrors source, standard library only, one behavior per test, behavioral names, public contracts, independent and deterministic, edge cases |
| [Types and data](conventions/types.md) | Complete annotations, named container shapes, explicit unions, abstract containers, frozen dataclasses, enums, type aliases |
| [Architecture](architecture.md) | One row from read to write, the decision model, the rules easy to miss |

## Adding a convention

Add it under the right H2 in the topic file, update that file's TOC, then add or update the row above.
