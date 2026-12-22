from __future__ import annotations

from dataclasses import replace

from ..character import SourceCharacter
from .model import PlanDecisions, RowDecision
from ..content import ContentCatalog
from .resolve import record_name
from .model import Outcome
from ..rows.character import CharacterActionRow, SPELL_ACTION_TYPE
from .actions import ACTION_TYPE_MASK, action_row_spec, active_action_spec

TALENT_TABLES = ("character_spell", "character_aura")
TALENT_NOTE = "talent removed; the point is free again"


def decide_talents(source: SourceCharacter, talent_spells: frozenset[int], source_catalog: ContentCatalog) -> PlanDecisions:
    """Return a drop decision for every talent row."""
    spell_and_aura_rows = {
        "character_spell": tuple(row for row in source.spells if row.spell in talent_spells),
        "character_aura": tuple(row for row in source.auras if row.spell in talent_spells),
    }
    action_rows = _talent_action_rows(source, talent_spells)
    spell_and_aura_decisions = tuple(
        RowDecision(
            table_name=table_name,
            outcome=Outcome.DROPPED,
            source_id=row.spell,
            source_name=record_name(source_catalog, "spell", row.spell),
            note=TALENT_NOTE,
            category="spell",
        )
        for table_name, rows in spell_and_aura_rows.items()
        for row in rows
    )
    action_decisions = tuple(
        RowDecision(
            table_name="character_action",
            outcome=Outcome.DROPPED,
            source_id=row.action,
            source_name=record_name(source_catalog, "spell", row.action),
            note=f"button {row.button}: talent removed",
            category="spell",
        )
        for row in action_rows
    )
    return PlanDecisions(decisions=spell_and_aura_decisions + action_decisions, tables=(*TALENT_TABLES, "character_action"))


def remove_talents_from_source(source: SourceCharacter, talent_spells: frozenset[int]) -> SourceCharacter:
    """Return the source character with every talent row removed."""
    action_rows = _talent_action_rows(source, talent_spells)
    return replace(
        source,
        spells=tuple(row for row in source.spells if row.spell not in talent_spells),
        auras=tuple(row for row in source.auras if row.spell not in talent_spells),
        actions=tuple(row for row in source.actions if row not in action_rows),
    )


def _talent_action_rows(source: SourceCharacter, talent_spells: frozenset[int]) -> tuple[CharacterActionRow, ...]:
    """Return the active-spec action buttons that point at a talent spell."""
    active_spec = active_action_spec(source)
    return tuple(
        row
        for row in source.actions
        if (row.type & ACTION_TYPE_MASK) == SPELL_ACTION_TYPE
        and row.action in talent_spells
        and action_row_spec(row) in (None, active_spec)
    )
