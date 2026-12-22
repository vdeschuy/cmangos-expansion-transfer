from __future__ import annotations

from dataclasses import replace

from ...db import ColumnsByTable
from ..character import SourceCharacter
from ..content import ContentCatalog
from .model import FieldChange, Outcome, PlanDecisions, RowDecision, RowToWrite, Values, merge_decisions
from .resolve import ReferenceDecision, record_name, resolve_reference
from .actions import decide_actions
from .character_row import CHARACTER_ROW_RESET_NOTES, CharacterRowTarget, decide_character_row
from .cooldowns import decide_cooldowns
from .items import decide_items
from .pets import decide_pets
from .reference_rows import CHILD_TABLE_REFERENCES, decide_reference_rows
from .skills import decide_skills
from .talents import decide_talents, remove_talents_from_source
from .unchanged import keep_unchanged_tables

__all__ = (
    "CHARACTER_ROW_RESET_NOTES",
    "CHILD_TABLE_REFERENCES",
    "CharacterRowTarget",
    "ContentCatalog",
    "FieldChange",
    "Outcome",
    "PlanDecisions",
    "ReferenceDecision",
    "RowDecision",
    "RowToWrite",
    "SourceCharacter",
    "Values",
    "decide_actions",
    "decide_character",
    "decide_character_row",
    "decide_cooldowns",
    "decide_items",
    "decide_pets",
    "decide_reference_rows",
    "decide_skills",
    "decide_talents",
    "keep_unchanged_tables",
    "merge_decisions",
    "record_name",
    "remove_talents_from_source",
    "resolve_reference",
)


def decide_character(
    source: SourceCharacter,
    source_catalog: ContentCatalog,
    target_catalog: ContentCatalog,
    target: CharacterRowTarget,
    target_tables: frozenset[str],
    talent_spells: frozenset[int] = frozenset(),
    target_columns_by_table: ColumnsByTable | None = None,
) -> PlanDecisions:
    """Decide every row and field the copy would touch, omitting target-absent decisions and table counts absent from the target or source.

    When a target column map is supplied, keep only the columns each target table has in each written row; tables absent from the map are left unchanged.
    """

    talent_decisions = decide_talents(source, talent_spells, source_catalog)
    source_without_talents = remove_talents_from_source(source, talent_spells)
    decisions = merge_decisions((
        talent_decisions,
        decide_reference_rows(source_without_talents, source_catalog, target_catalog),
        decide_skills(source_without_talents, source_catalog, target_catalog, target.expansion),
        decide_actions(source_without_talents, source_catalog, target_catalog),
        decide_cooldowns(source_without_talents, source_catalog),
        decide_items(source_without_talents, source_catalog, target_catalog, target.expansion),
        keep_unchanged_tables(source_without_talents),
        decide_pets(source_without_talents, source_catalog, target_catalog),
        decide_character_row(source_without_talents, source_catalog, target_catalog, target),
    ))
    filtered_decisions = _without_absent_tables(decisions, target_tables, source.existing_tables)
    return _with_target_columns(filtered_decisions, target_columns_by_table)


def _without_absent_tables(decisions: PlanDecisions, target_tables: frozenset[str], existing_tables: frozenset[str] | None) -> PlanDecisions:
    """Keep decisions for target tables and table counts for tables present in both source and target.

    When the source tables are unknown (`None`), the target alone filters the counts.
    """
    return PlanDecisions(
        decisions=tuple(decision for decision in decisions.decisions if decision.table_name in target_tables),
        tables=tuple(
            table_name
            for table_name in decisions.tables
            if table_name in target_tables and (existing_tables is None or table_name in existing_tables)
        ),
    )


def _with_target_columns(decisions: PlanDecisions, target_columns_by_table: ColumnsByTable | None) -> PlanDecisions:
    """Keep only the columns the target table has when a column map is supplied."""
    if target_columns_by_table is None:
        return decisions
    allowed_by_table = {table_name: frozenset(columns) for table_name, columns in target_columns_by_table.items()}
    return PlanDecisions(
        decisions=tuple(_project_decision(decision, allowed_by_table) for decision in decisions.decisions),
        tables=decisions.tables,
    )


def _project_decision(decision: RowDecision, allowed_by_table: dict[str, frozenset[str]]) -> RowDecision:
    """Drop the columns this decision would write that its target table does not have."""
    if decision.target_values is None:
        return decision
    allowed_columns = allowed_by_table.get(decision.table_name)
    if allowed_columns is None:
        return decision
    if all(column_name in allowed_columns for column_name in decision.target_values):
        return decision
    target_values = {
        column_name: value
        for column_name, value in decision.target_values.items()
        if column_name in allowed_columns
    }
    return replace(decision, target_values=target_values)
