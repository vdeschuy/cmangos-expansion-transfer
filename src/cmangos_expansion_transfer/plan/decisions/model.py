from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from enum import Enum

from ...rows import Value

Values = Mapping[str, Value]


class Outcome(str, Enum):
    """What happens to one source row or reference."""

    KEPT = "kept"
    MAPPED = "mapped"
    DROPPED = "dropped"
    RESET = "reset"


@dataclass(frozen=True)
class RowToWrite:
    """One row as the copy will write it, with every mapping already applied."""

    table_name: str
    columns: dict[str, Value]


@dataclass(frozen=True)
class FieldChange:
    """One field changed inside a written row, mapped or reset, with its report sentence."""

    column_names: tuple[str, ...]
    note: str
    outcome: Outcome = Outcome.RESET
    old_values: Values = field(default_factory=dict)
    new_values: Values = field(default_factory=dict)
    source_id: int | None = None
    source_name: str = ""
    target_id: int | None = None

    def __post_init__(self) -> None:
        if self.outcome not in (Outcome.MAPPED, Outcome.RESET):
            raise ValueError("a field change is mapped or reset")
        object.__setattr__(self, "old_values", dict(self.old_values))
        object.__setattr__(self, "new_values", dict(self.new_values))


@dataclass(frozen=True)
class RowDecision:
    """What happens to one source row, and every value it needs."""

    table_name: str
    outcome: Outcome
    source_id: int | None = None
    source_name: str = ""
    target_id: int | None = None
    target_values: Values | None = None
    field_changes: tuple[FieldChange, ...] = ()
    note: str = ""
    category: str = ""

    def __post_init__(self) -> None:
        if self.outcome is Outcome.RESET:
            raise ValueError("a row is kept, mapped or dropped; a reset is a field change")
        if self.outcome is Outcome.DROPPED and self.target_values is not None:
            raise ValueError(f"{self.table_name}: a dropped row has no values to write")
        if self.outcome is not Outcome.DROPPED and self.target_values is None:
            raise ValueError(f"{self.table_name}: a written row needs its values")
        if self.outcome is Outcome.MAPPED and self.target_id is None:
            raise ValueError(f"{self.table_name}: a mapped row needs a target ID")
        object.__setattr__(self, "target_values", None if self.target_values is None else dict(self.target_values))


@dataclass(frozen=True)
class PlanDecisions:
    """Every row decision of one copy, with the views the report and the writer need."""

    decisions: tuple[RowDecision, ...] = ()
    tables: tuple[str, ...] = ()

    @property
    def written_rows(self) -> tuple[RowToWrite, ...]:
        """Return the rows to insert, in decision order."""
        return tuple(
            RowToWrite(decision.table_name, dict(decision.target_values))
            for decision in self.decisions
            if decision.target_values is not None
        )

    @property
    def kept_by_table(self) -> dict[str, int]:
        """Count the kept rows of each table, listing a considered table even at zero."""
        kept: dict[str, int] = {table_name: 0 for table_name in self.tables}
        for decision in self.decisions:
            if decision.outcome is Outcome.KEPT:
                kept[decision.table_name] = kept.get(decision.table_name, 0) + 1
        return kept

    @property
    def field_changes(self) -> tuple[FieldChange, ...]:
        """Return every field change, in decision order."""
        return tuple(change for decision in self.decisions for change in decision.field_changes)

    @property
    def counts(self) -> dict[Outcome, int]:
        """Count the rows of each outcome, and the field changes of each kind."""
        counts = {decision: 0 for decision in Outcome if decision is not Outcome.RESET}
        for row_decision in self.decisions:
            counts[row_decision.outcome] += 1
        changes = self.field_changes
        counts[Outcome.RESET] = sum(1 for change in changes if change.outcome is Outcome.RESET)
        return counts


def merge_decisions(decisions: Iterable[PlanDecisions]) -> PlanDecisions:
    """Combine decision sets, keeping their order and every declared table."""
    parts = tuple(decisions)
    return PlanDecisions(
        decisions=tuple(row_decision for part in parts for row_decision in part.decisions),
        tables=tuple(dict.fromkeys(table_name for part in parts for table_name in part.tables)),
    )
