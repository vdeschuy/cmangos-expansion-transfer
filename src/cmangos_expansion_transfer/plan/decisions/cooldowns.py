from __future__ import annotations

from ..character import SourceCharacter
from .model import PlanDecisions, RowDecision
from ..content import ContentCatalog
from .resolve import record_name
from .model import Outcome
from ..rows.character import CharacterSpellCooldownRow

CHARACTER_SPELL_COOLDOWN_TABLE = "character_spell_cooldown"


def decide_cooldowns(source: SourceCharacter, source_catalog: ContentCatalog) -> PlanDecisions:
    """Drop every character spell cooldown: a copied character starts without cooldowns."""
    decisions = tuple(_dropped_cooldown(row, source_catalog) for row in source.spell_cooldowns)
    return PlanDecisions(decisions=decisions, tables=(CHARACTER_SPELL_COOLDOWN_TABLE,))


def _dropped_cooldown(row: CharacterSpellCooldownRow, source_catalog: ContentCatalog) -> RowDecision:
    """Return the drop decision for one spell cooldown row."""
    return RowDecision(
        table_name=CHARACTER_SPELL_COOLDOWN_TABLE,
        outcome=Outcome.DROPPED,
        source_id=row.spell_id,
        source_name=record_name(source_catalog, "spell", row.spell_id),
        note="cooldown not carried",
        category="spell",
    )
