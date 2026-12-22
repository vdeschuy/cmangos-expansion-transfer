from __future__ import annotations

from ..character import SourceCharacter
from .model import PlanDecisions, RowDecision
from ..content import ContentCatalog
from .resolve import ReferenceDecision, record_name, resolve_reference
from .model import Outcome
from ...rows import Value

from ..rows.character import ACTION_CATEGORY_BY_TYPE, ACTION_TYPE_MASK, MACRO_ACTION_TYPE, CharacterActionRow

CHARACTER_ACTION_TABLE = "character_action"


def decide_actions(
    source: SourceCharacter,
    source_catalog: ContentCatalog,
    target_catalog: ContentCatalog,
) -> PlanDecisions:
    """Decide every action button for the active action bar: macros are kept, spells and items are resolved."""
    active_spec = active_action_spec(source)
    decisions = tuple(
        _decide_action_for_spec(row, active_spec, source_catalog, target_catalog)
        for row in source.actions
    )
    return PlanDecisions(decisions=decisions, tables=(CHARACTER_ACTION_TABLE,))


def active_action_spec(source: SourceCharacter) -> int:
    if source.character is None:
        return 0
    spec = _optional_stored_int(source.character.values.get("activeSpec"))
    return 0 if spec is None else spec


def action_row_spec(row: CharacterActionRow) -> int | None:
    return _optional_stored_int(row.values.get("spec"))


def _optional_stored_int(raw_value: Value) -> int | None:
    if raw_value in (None, "", "NULL"):
        return None
    return int(raw_value)


def _decide_action_for_spec(
    row: CharacterActionRow,
    active_spec: int,
    source_catalog: ContentCatalog,
    target_catalog: ContentCatalog,
) -> RowDecision:
    """Drop action rows belonging to another spec, then decide the active row."""
    row_spec = action_row_spec(row)
    if row_spec is not None and row_spec != active_spec:
        return RowDecision(
            table_name=CHARACTER_ACTION_TABLE,
            outcome=Outcome.DROPPED,
            source_id=row.action,
            note=f"button {row.button}: action bar spec {row_spec} not carried",
            category="action",
        )
    return _decide_action(row, source_catalog, target_catalog)


def _decide_action(
    row: CharacterActionRow,
    source_catalog: ContentCatalog,
    target_catalog: ContentCatalog,
) -> RowDecision:
    """Return the decision for one action button row."""
    action_id = row.action
    action_type = row.type & ACTION_TYPE_MASK
    if action_type == MACRO_ACTION_TYPE:
        return RowDecision(table_name=CHARACTER_ACTION_TABLE, outcome=Outcome.KEPT, target_values=dict(row))
    category = ACTION_CATEGORY_BY_TYPE.get(action_type)
    if category is None:
        return RowDecision(
            table_name=CHARACTER_ACTION_TABLE,
            outcome=Outcome.DROPPED,
            source_id=action_id,
            note=f"button {row.button}: unsupported type {action_type}",
            category="action",
        )
    resolution = resolve_reference(category, action_id, source_catalog, target_catalog)
    return RowDecision(
        table_name=CHARACTER_ACTION_TABLE,
        outcome=resolution.outcome,
        source_id=action_id,
        source_name=record_name(source_catalog, category, action_id),
        target_id=resolution.target_id,
        target_values=_action_target_values(row, resolution),
        note=f"button {row.button}" if resolution.outcome is not Outcome.KEPT else "",
        category=category,
    )


def _action_target_values(row: CharacterActionRow, resolution: ReferenceDecision) -> dict | None:
    """Return the values to write for a resolved button, none when dropped."""
    if resolution.outcome is Outcome.KEPT:
        return dict(row)
    if resolution.outcome is Outcome.MAPPED:
        return {**row, "action": resolution.target_id}
    return None
