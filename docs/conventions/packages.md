# Package conventions

## Contents

- [Packages and imports](#packages-and-imports)
- [Layout](#layout)

## Packages and imports

- **Export a package's public names from its root and list them in `__all__`.** Callers import the package, not its modules, so names can move between files without breaking callers.
- **Inside a package, import the submodule you need directly.** The import names where the value lives and avoids running the package `__init__` while one of its modules is still loading; outside callers use the root.

## Layout

- **Group files by concept, not by kind.** A concept's types, rules and helpers live together in its package; scattered across sibling packages, every change searches all of them.
- **Give each distinct behaviour its own module.** A module named for the behaviour it owns shows where to look and what a change affects; mixing several hides which code serves which.
- **Keep package dependencies one-way.** A package must not import from one that imports it, directly or indirectly; a file that needs the other concept's types belongs with that concept.
