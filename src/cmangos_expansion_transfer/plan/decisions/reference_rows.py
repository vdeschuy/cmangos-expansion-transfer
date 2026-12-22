from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from ..character import SourceCharacter
from .model import PlanDecisions, RowDecision, merge_decisions
from ..content import ContentCatalog
from .resolve import record_name, resolve_reference
from .model import Outcome


@dataclass(frozen=True)
class ChildTableReference:
    """A child table, the source field that holds it, and the reference column it carries."""

    table_name: str
    field_name: str
    id_column: str
    category: str


CHILD_TABLE_REFERENCES = (
    ChildTableReference("character_spell", "spells", "spell", "spell"),
    ChildTableReference("character_aura", "auras", "spell", "spell"),
    ChildTableReference("character_reputation", "reputations", "faction", "faction"),
    ChildTableReference("character_queststatus", "quest_statuses", "quest", "quest"),
    ChildTableReference("character_queststatus_daily", "quest_statuses_daily", "quest", "quest"),
    ChildTableReference("character_queststatus_weekly", "quest_statuses_weekly", "quest", "quest"),
    ChildTableReference("character_queststatus_monthly", "quest_statuses_monthly", "quest", "quest"),
)


def decide_reference_rows(
    source: SourceCharacter,
    source_catalog: ContentCatalog,
    target_catalog: ContentCatalog,
) -> PlanDecisions:
    """Decide the content rows of every reference table."""
    return merge_decisions(
        decide_rows(getattr(source, child_table_reference.field_name), child_table_reference, source_catalog, target_catalog) for child_table_reference in CHILD_TABLE_REFERENCES
    )


def decide_rows(
    source_rows: Iterable[object],
    child_table_reference: ChildTableReference,
    source_catalog: ContentCatalog,
    target_catalog: ContentCatalog,
    note: str = "",
) -> PlanDecisions:
    """Decide one table's reference column: keep, map or drop each row."""
    decisions: list[RowDecision] = []
    for source_row in source_rows:
        source_record_id = getattr(source_row, child_table_reference.id_column)
        resolution = resolve_reference(child_table_reference.category, source_record_id, source_catalog, target_catalog)
        target_values = None
        if resolution.outcome is Outcome.KEPT:
            target_values = dict(source_row)
        elif resolution.outcome is Outcome.MAPPED:
            target_values = {**source_row, child_table_reference.id_column: resolution.target_id}
        decisions.append(RowDecision(
            table_name=child_table_reference.table_name,
            outcome=resolution.outcome,
            source_id=source_record_id,
            source_name=record_name(source_catalog, child_table_reference.category, source_record_id),
            target_id=resolution.target_id,
            target_values=target_values,
            note=note,
            category=child_table_reference.category,
        ))
    return PlanDecisions(decisions=tuple(decisions), tables=(child_table_reference.table_name,))
