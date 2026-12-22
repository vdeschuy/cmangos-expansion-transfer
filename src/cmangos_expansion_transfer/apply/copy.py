from __future__ import annotations

from pathlib import Path

from ..config import Config
from ..db import find_dump_client, open_stack_clients, read_table_engines
from ..plan.build import build_plan
from .backup_characters import write_characters_dump
from .summary import ApplySummary
from .probe_realm import read_realms, require_realms_stopped
from .files import require_absent, require_parent_directory
from .review_plan import read_reviewed_report, require_reviewed_report
from .target_identifiers import allocate_identifiers
from .write import build_write_plan, require_transactional_engines, write_character


def apply(config: Config, character_name: str, account_name: str, report_path: Path, backup_path: Path) -> ApplySummary:
    """Write one character after proving the reviewed plan still holds."""
    report_path = Path(report_path)
    backup_path = Path(backup_path)
    reviewed_bytes = read_reviewed_report(report_path)
    require_absent(backup_path)
    require_parent_directory(backup_path)
    with open_stack_clients(config) as (source_client, target_client):
        character_plan = build_plan(
            config=config,
            character_name=character_name,
            account_name=account_name,
            source_client=source_client,
            target_client=target_client,
        )
        require_reviewed_report(character_plan, report_path, reviewed_bytes)
        require_realms_stopped(read_realms(target_client, config.target.realmd_db))
        written_rows = character_plan.decisions.written_rows
        written_tables = {row.table_name for row in written_rows}
        require_transactional_engines(read_table_engines(target_client, config.target.characters_db, written_tables), written_tables)
        write_characters_dump(target_client, backup_path, find_dump_client(config.mysql_dump_client))
        target_identifiers = allocate_identifiers(
            target_client, config.target.characters_db, character_plan.character.guid, written_rows
        )
        write_plan = build_write_plan(written_rows, target_identifiers)
        write_character(target_client, config.target.characters_db, write_plan)
    return ApplySummary(
        character_name=character_plan.character.name,
        source_guid=character_plan.character.guid,
        target_guid=target_identifiers.character,
        account_name=character_plan.account.username,
        backup_path=backup_path,
        rows_written=sum(write_plan.rows_by_table.values()),
        tables_written=len(write_plan.rows_by_table),
    )
