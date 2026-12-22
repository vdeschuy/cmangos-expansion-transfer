from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from .model import CharacterPlan
from .decisions import Outcome


@dataclass(frozen=True)
class ReportRow:
    """One line of the report, derived from a decision or a field change."""

    table_name: str
    source_id: int | None
    source_name: str
    target_id: int | None
    outcome: Outcome
    note: str


def render_report(character_plan: CharacterPlan) -> str:
    """Render one character plan, sorting every list so two runs agree."""
    report_rows = _report_rows(character_plan)
    lines: list[str] = []
    lines.extend(_header_lines(character_plan))
    lines.extend(_summary_lines(character_plan))
    lines.extend(_kept_lines(character_plan))
    lines.extend(_mapped_lines(report_rows))
    lines.extend(_dropped_lines(report_rows))
    lines.extend(_dropped_table_lines(character_plan))
    lines.extend(_reset_lines(report_rows))
    lines.extend(_not_transferred_lines(character_plan))
    return "\n".join(lines) + "\n"


def _header_lines(character_plan: CharacterPlan) -> list[str]:
    character = character_plan.character
    account = character_plan.account
    return [
        "# Character copy plan",
        "",
        f"- Character: {character.name} (source GUID {character.guid}), level {character.level}, race {character.race}, class {character.class_id}",
        f"- Source expansion: {character_plan.source_expansion}",
        f"- Target expansion: {character_plan.target_expansion}, account `{account.username}` (id {account.account_id})",
        "",
    ]


def _summary_lines(character_plan: CharacterPlan) -> list[str]:
    counts = character_plan.decisions.counts
    rows = (
        ("Kept", counts[Outcome.KEPT]),
        ("Mapped", counts[Outcome.MAPPED]),
        ("Dropped", counts[Outcome.DROPPED]),
        ("Reset", counts[Outcome.RESET]),
    )
    return _table_lines("## Summary", ("Outcome", "Rows"), [(label, str(count)) for label, count in rows])


def _kept_lines(character_plan: CharacterPlan) -> list[str]:
    rows = [(table_name, str(kept_rows)) for table_name, kept_rows in sorted(character_plan.decisions.kept_by_table.items())]
    return _table_lines("## Kept rows per table", ("Table", "Rows"), rows)


def _mapped_lines(report_rows: tuple[ReportRow, ...]) -> list[str]:
    rows = [
        (row.table_name, _id_text(row), row.source_name, _target_id_text(row))
        for row in _sorted_rows(report_rows, Outcome.MAPPED)
    ]
    return _table_lines("## Mapped rows", ("Table", "ID", "Name", "Target ID"), rows)


def _dropped_lines(report_rows: tuple[ReportRow, ...]) -> list[str]:
    return _entry_lines("## Dropped rows", "Note", report_rows, Outcome.DROPPED)


def _reset_lines(report_rows: tuple[ReportRow, ...]) -> list[str]:
    return _entry_lines("## Reset rows", "Reset", report_rows, Outcome.RESET)


def _entry_lines(heading: str, last_heading: str, report_rows: tuple[ReportRow, ...], outcome: Outcome) -> list[str]:
    rows = [(row.table_name, _id_text(row), row.source_name, row.note) for row in _sorted_rows(report_rows, outcome)]
    return _table_lines(heading, ("Table", "ID", "Name", last_heading), rows)


def _report_rows(character_plan: CharacterPlan) -> tuple[ReportRow, ...]:
    """Flatten every decision and field change into the lines the report can print."""
    rows: list[ReportRow] = []
    for decision in character_plan.decisions.decisions:
        if decision.outcome is not Outcome.KEPT:
            rows.append(ReportRow(decision.table_name, decision.source_id, decision.source_name, decision.target_id, decision.outcome, decision.note))
        for change in decision.field_changes:
            rows.append(ReportRow(decision.table_name, change.source_id, change.source_name, change.target_id, change.outcome, change.note))
    return tuple(rows)


def _sorted_rows(report_rows: tuple[ReportRow, ...], outcome: Outcome) -> list[ReportRow]:
    matching = [row for row in report_rows if row.outcome is outcome]
    return sorted(matching, key=_row_sort_key)


def _row_sort_key(row: ReportRow) -> tuple[str, int, str, str, int, str]:
    """Order rows by their whole content, so ties cannot depend on query order."""
    return (row.table_name, row.source_id or 0, row.note, row.source_name, row.target_id or 0, row.outcome.value)


def _id_text(row: ReportRow) -> str:
    """Return the source ID, or nothing for a row that has no single ID."""
    return "" if row.source_id is None else str(row.source_id)


def _target_id_text(row: ReportRow) -> str:
    return "" if row.target_id is None else str(row.target_id)


def _dropped_table_lines(character_plan: CharacterPlan) -> list[str]:
    rows = [(dropped_table.table_name, dropped_table.reason) for dropped_table in character_plan.dropped_tables]
    return _table_lines("## Dropped tables", ("Table", "Reason"), rows)


def _not_transferred_lines(character_plan: CharacterPlan) -> list[str]:
    lines = ["## Not transferred", ""]
    lines.extend(f"- **{category.label}**: {category.note}" for category in character_plan.not_transferred)
    lines.append("")
    return lines


def _table_lines(heading: str, headings: tuple[str, ...], rows: Iterable[tuple[str, ...]]) -> list[str]:
    body = list(rows)
    if not body:
        return [heading, "", "None.", ""]
    return [heading, "", *_table(headings, body), ""]


def _table(headings: tuple[str, ...], rows: Iterable[tuple[str, ...]]) -> list[str]:
    lines = [
        "| " + " | ".join(headings) + " |",
        "|" + "|".join("---" for _ in headings) + "|",
    ]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return lines
