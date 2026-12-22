from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ApplySummary:
    """What the command prints after a completed copy."""

    character_name: str
    source_guid: int
    target_guid: int
    account_name: str
    backup_path: Path
    rows_written: int
    tables_written: int
