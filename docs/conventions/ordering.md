# Ordering conventions

## Contents

- [Constants](#constants)
- [Classes and their methods](#classes-and-their-methods)
- [Functions in a module](#functions-in-a-module)

## Constants

- **Constants sit at the top of a module.** Every module-level value is declared before any function or class that reads it, so a reader meets the names before the code that spells them.
- **A constant's comment stays directly above it.** The reason a value exists travels with the value, not into the function that reads it.

## Classes and their methods

- **A class sits above the functions that take it as a parameter.** A module whose functions are typed against one class puts that class first, so the shape arrives before the operations on it.
- **Dunders open the class body.** `__init__` and the `__enter__`/`__exit__` pair say how the class is used, so they come before the methods that do the work.
- **Public methods come before private ones.** A method whose name starts with an underscore sits below every method a caller uses.
- **Private methods follow the order their callers need them.** Within that group, a method sits below the last method that calls it.

## Functions in a module

- **Public first, private below.** The functions a caller uses come before the underscore ones, so a reader meets the entry point before its helpers.
- **An entry point comes first.** A function that no other function in the module calls opens the section, ahead of anything it calls.
- **A function sits directly below the only function that calls it.** The definition follows its single use, so a reader never carries a name down the file.
- **A shared function sits below the last of its callers.** When several functions call it, it goes after them all, so no reader has to jump upwards to find it.
- **A public function stays above the private block.** When a private function calls a public one, the public one keeps its place; the private block is read last regardless.