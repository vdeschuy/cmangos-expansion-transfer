from __future__ import annotations

from ..character import SourceCharacter
from .model import PlanDecisions, RowDecision
from .model import Outcome

# The source field and table of every table the copy carries as-is.
KEPT_UNCHANGED_FIELDS = (("account_data", "character_account_data"), ("declined_names", "character_declinedname"))
KEPT_UNCHANGED_TABLES = tuple(table_name for _, table_name in KEPT_UNCHANGED_FIELDS)


def keep_unchanged_tables(source: SourceCharacter) -> PlanDecisions:
    """Keep every row of every table the copy carries unchanged."""
    return PlanDecisions(
        decisions=tuple(
            RowDecision(table_name=table_name, outcome=Outcome.KEPT, target_values=dict(row))
            for field_name, table_name in KEPT_UNCHANGED_FIELDS
            for row in getattr(source, field_name)
        ),
        tables=KEPT_UNCHANGED_TABLES,
    )
