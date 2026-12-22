from __future__ import annotations

from dataclasses import dataclass

from ..model import DroppedTable, NotTransferredCategory
from ...expansion import Expansion


@dataclass(frozen=True)
class TransferDirection:
    """What one source-to-target pair says about the tables it cannot carry."""

    source_expansion: Expansion
    target_expansion: Expansion
    dropped_tables: tuple[DroppedTable, ...]
    not_transferred: tuple[NotTransferredCategory, ...]
