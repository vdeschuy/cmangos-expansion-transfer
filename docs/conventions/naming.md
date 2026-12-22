# Naming conventions

## Contents

- [Names](#names)

## Names

- **Use identifiers that reveal their intent.** A reader should know what a value holds or a function does without tracing every use.
- **Use one word for one thing.** If a mapping is `target_values` in one function, call it `target_values` in the next one; a second name for the same value makes the reader ask whether it changed.
- **Spell words out unless the short form is the domain's own term.** Write `enchantment_values`, not `ench_vals`; `GUID` and `DBC` stay because that is what the game and schema call them.
- **Let scope set a name's length.** A loop index may be `slot` or `row`; a module constant or parameter needs the full role it plays.
- **Use Python's standard name shapes.** `CapWords` for classes, `lower_underscore` for functions and values, `UPPER_UNDERSCORE` for constants, and a leading `_` only for module-private helpers.
- **Leave the type out of the name.** `values_by_item_guid`, not `values_by_item_guid_dict`; the annotation or literal already says what it is.
- **Name literals that carry meaning.** A bare number or string hides why it is there and repeated copies drift apart; use a named constant or derive it from the structure that owns it.
