# Comments and docstrings conventions

## Contents

- [Comments](#comments)
- [Docstrings](#docstrings)

## Comments

- **Explain what the code cannot show.** Use comments for the reason a rule exists, domain meanings, invariants and non-obvious branches; a comment that restates the next line is a prompt to extract a helper instead.
- **Put the reason next to the code it explains.** The reason for a constant sits above it and the reason for a branch above that branch, so the reader never has to search for it.
- **A comment between statements is fine when it clarifies intent and a helper would be impractical.** Not every block is a named step; say what it is for in place.
- **Keep comments true.** A comment that disagrees with the code is worse than none; update it in the same change that changes the code.

## Docstrings

- **Document every public module, class and function.** Callers meet the docstring first, before the code it describes.
- **Document a private helper when its name and body are not the whole story.** It is read beside its caller, so it needs prose only when the contract would otherwise be hidden.
- **Document the contract, not the signature.** The docstring says what the function does for its caller — behaviour, side effects, errors — and does not list parameters the annotation already names.
- **Start a docstring with a verb and end it with a period.** "Return the parsed rows." reads as an instruction to do the thing; a longer description continues after a blank line.
