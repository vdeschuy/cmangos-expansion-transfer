"""Canonical digests of a character plan, so decisions can be compared across changes."""

from __future__ import annotations

import hashlib
import json

from cmangos_expansion_transfer.plan.model import CharacterPlan
from cmangos_expansion_transfer.plan.decisions import Outcome


def digest_plan(character_plan: CharacterPlan) -> dict[str, object]:
    """Return a JSON-serialisable digest of the plan's decisions and written values."""
    entries_by_table: dict[str, list[str]] = {}
    for decision in character_plan.decisions.decisions:
        if decision.outcome is not Outcome.KEPT:
            _add(entries_by_table, decision.table_name, decision.source_id, decision.source_name, decision.target_id, decision.outcome, decision.note)
        for change in decision.field_changes:
            _add(entries_by_table, decision.table_name, change.source_id, change.source_name, change.target_id, change.outcome, change.note)
    rows_by_table: dict[str, list[str]] = {}
    for row in character_plan.decisions.written_rows:
        rows_by_table.setdefault(row.table_name, []).append(_row_text(row.columns))
    table_digests = {
        table_name: _sha256({
            "entries": sorted(entries_by_table.get(table_name, ())),
            "rows": sorted(rows_by_table.get(table_name, ())),
        })
        for table_name in sorted(set(entries_by_table) | set(rows_by_table))
    }
    character = character_plan.character
    counts = character_plan.decisions.counts
    return {
        "character": {
            "name": character.name,
            "guid": character.guid,
            "account": character.account,
            "level": character.level,
            "race": character.race,
            "class_id": character.class_id,
        },
        "counts": {
            "kept": counts[Outcome.KEPT],
            "mapped": counts[Outcome.MAPPED],
            "dropped": counts[Outcome.DROPPED],
            "reset": counts[Outcome.RESET],
        },
        "kept_by_table": dict(sorted(character_plan.decisions.kept_by_table.items())),
        "tables": table_digests,
    }


def digest_plan_text(character_plan: CharacterPlan) -> str:
    """Return the digest as indented JSON, for a golden file or a readable difference."""
    return json.dumps(digest_plan(character_plan), indent=2, sort_keys=True) + "\n"


def _add(entries_by_table: dict[str, list[str]], table_name: str, source_id: int | None, source_name: str, target_id: int | None, outcome: Outcome, note: str) -> None:
    entries_by_table.setdefault(table_name, []).append(json.dumps(
        [source_id, source_name, target_id, outcome.value, note],
        ensure_ascii=False,
    ))


def _row_text(columns: dict[str, object]) -> str:
    return json.dumps(sorted([column_name, repr(value)] for column_name, value in columns.items()), ensure_ascii=False)


def _sha256(payload: object) -> str:
    text = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
