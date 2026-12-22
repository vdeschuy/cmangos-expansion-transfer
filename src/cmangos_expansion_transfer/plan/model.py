from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .character import CharacterSummary
from .decisions import PlanDecisions
from ..expansion import Expansion


@dataclass(frozen=True)
class TargetAccount:
    """The account that will own the copied character."""

    account_id: int
    username: str


@dataclass(frozen=True)
class ExistingTargetCharacter:
    """A character already using the target name."""

    guid: int
    name: str


@dataclass(frozen=True)
class DroppedTable:
    """A source table dropped as a whole, with the reason the report gives."""

    table_name: str
    reason: str


@dataclass(frozen=True)
class NotTransferredCategory:
    """A category outside the copy and the note the report prints for it."""

    label: str
    note: str


@dataclass(frozen=True)
class CharacterPlan:
    """Everything one reviewed copy would keep, map, drop or reset."""

    character: CharacterSummary
    source_expansion: Expansion
    target_expansion: Expansion
    account: TargetAccount
    decisions: PlanDecisions
    dropped_tables: tuple[DroppedTable, ...] = ()
    not_transferred: tuple[NotTransferredCategory, ...] = ()


@dataclass(frozen=True)
class PlanSummary:
    """What the command prints once the report is written."""

    character_name: str
    source_guid: int
    account_name: str
    report_path: Path
    kept: int
    mapped: int
    dropped: int
    reset: int
