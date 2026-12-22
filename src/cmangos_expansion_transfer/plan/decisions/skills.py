from __future__ import annotations

from ..character import SourceCharacter
from ..content import ContentCatalog
from ...expansion import Expansion
from .model import Outcome, PlanDecisions, RowDecision
from .reference_rows import ChildTableReference, decide_rows

CHARACTER_SKILL_TABLE = "character_skills"
RIDING_SKILL_ID = 762
# The character level at which each expansion lets a character learn Riding.
RIDING_SKILL_MINIMUM_LEVELS = {Expansion.CLASSIC: 40, Expansion.TBC: 30, Expansion.WOTLK: 20}
CHARACTER_SKILL_REFERENCE = ChildTableReference(CHARACTER_SKILL_TABLE, "skills", "skill", "skill")


def decide_skills(
    source: SourceCharacter,
    source_catalog: ContentCatalog,
    target_catalog: ContentCatalog,
    target_expansion: Expansion,
) -> PlanDecisions:
    """Decide each skill row, dropping Riding below the target expansion's minimum level."""
    decisions = decide_rows(source.skills, CHARACTER_SKILL_REFERENCE, source_catalog, target_catalog)
    riding_minimum_level = RIDING_SKILL_MINIMUM_LEVELS[target_expansion]
    if source.summary.level >= riding_minimum_level:
        return decisions
    return PlanDecisions(
        decisions=tuple(
            _drop_unavailable_riding(decision, target_expansion, riding_minimum_level)
            for decision in decisions.decisions
        ),
        tables=decisions.tables,
    )


def _drop_unavailable_riding(
    decision: RowDecision,
    target_expansion: Expansion,
    riding_minimum_level: int,
) -> RowDecision:
    if decision.source_id != RIDING_SKILL_ID or decision.outcome is Outcome.DROPPED:
        return decision
    return RowDecision(
        table_name=decision.table_name,
        outcome=Outcome.DROPPED,
        source_id=decision.source_id,
        source_name=decision.source_name,
        note=f"riding requires level {riding_minimum_level} in {target_expansion}",
        category=decision.category,
    )
