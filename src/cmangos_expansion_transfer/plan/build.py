from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..config import Config, StackConfig
from ..db import ColumnsByTable, DatabaseClient, open_stack_clients, read_column_names_by_table, read_existing_tables, sql_text_literal
from ..dbc import read_record_ids, read_talent_spell_ids
from ..errors import ConfigError, ValidationError
from ..expansion import Expansion
from ..validate import require_valid_config, validate_stacks
from .character import PLANNED_TABLES, CharacterSummary, SourceCharacter, read_character_summary, read_source_character
from .content import used_world_ids_by_category
from .decisions import CharacterRowTarget, decide_character
from .directions import TransferDirection, direction_for
from .model import (
    CharacterPlan,
    DroppedTable,
    ExistingTargetCharacter,
    NotTransferredCategory,
    PlanSummary,
    TargetAccount,
)
from .decisions import Outcome, PlanDecisions
from .content import ContentCatalog, merge_catalogs, read_dbc_catalog, read_world_catalog
from .report import render_report
from .start_location import read_start_location

# The level cap of each expansion. Later directions read the target's cap, so no direction is baked into the check.
LEVEL_CAPS = {Expansion.CLASSIC: 60, Expansion.TBC: 70, Expansion.WOTLK: 80}

TARGET_ACCOUNT_QUERY = "SELECT id, username FROM account WHERE username = {name_literal}"
TARGET_CHARACTER_QUERY = "SELECT guid, name FROM characters WHERE name = {name_literal}"

TITLE_COLUMNS = ("chosenTitle", "knownTitles")


@dataclass(frozen=True)
class PlanSubject:
    """The character being copied, and the target's allowed races and classes."""

    character: CharacterSummary
    target_expansion: Expansion
    target_races: frozenset[int]
    target_classes: frozenset[int]


@dataclass(frozen=True)
class PlanContent:
    """Everything the rules need that is not the character itself."""

    source_character: SourceCharacter
    source_catalog: ContentCatalog
    target_catalog: ContentCatalog
    character_row_target: CharacterRowTarget
    target_columns_by_table: ColumnsByTable
    talent_spells: frozenset[int]
    target_tables: frozenset[str]
    direction: TransferDirection


def plan(config: Config, character_name: str, account_name: str, report_path: Path) -> PlanSummary:
    """Plan one character copy, write the report and return its summary."""
    report_path = Path(report_path)
    require_free_report_path(report_path)
    with open_stack_clients(config) as (source_client, target_client):
        character_plan = build_plan(config, character_name, account_name, source_client, target_client)
    write_report_file(report_path, render_report(character_plan))
    return summarise_character_plan(character_plan, report_path)


def require_free_report_path(report_path: Path) -> None:
    """Raise ConfigError when the report file already exists."""
    if report_path.exists():
        raise ConfigError(f"{report_path}: report file already exists; refusing to overwrite it")


def build_plan(config: Config, character_name: str, account_name: str, source_client: DatabaseClient, target_client: DatabaseClient) -> CharacterPlan:
    """Read, decide and assemble one copy, step by step."""
    require_stacks_usable(config, source_client, target_client)
    subject = read_subject(config, source_client, character_name)
    require_eligible(subject)
    account = require_target_ready(target_client, config, character_name, account_name)
    content = gather_content(config, source_client, target_client, subject, account)
    decisions = decide_character(
        source=content.source_character,
        source_catalog=content.source_catalog,
        target_catalog=content.target_catalog,
        target=content.character_row_target,
        target_tables=content.target_tables,
        talent_spells=content.talent_spells,
        target_columns_by_table=content.target_columns_by_table,
    )
    return assemble_plan(config, subject, account, content, decisions)


def require_stacks_usable(config: Config, source_client: DatabaseClient, target_client: DatabaseClient) -> None:
    """Refuse an invalid configuration or a stack whose versions do not match."""
    require_valid_config(config)
    validate_stacks(config, source_client, target_client)


def read_subject(config: Config, source_client: DatabaseClient, character_name: str) -> PlanSubject:
    """Read the character, and the target's allowed races and classes."""
    character = read_character_summary(source_client, config.source.characters_db, character_name)
    target_races, target_classes = _allowed_race_and_class_ids(config.target)
    return PlanSubject(
        character=character,
        target_expansion=config.target.expansion,
        target_races=target_races,
        target_classes=target_classes
    )


def require_eligible(subject: PlanSubject) -> None:
    """Refuse a character the target cannot hold."""
    require_eligible_character(subject.character, subject.target_expansion, subject.target_races, subject.target_classes)


def require_eligible_character(character: CharacterSummary, target_expansion: Expansion, target_races: frozenset[int], target_classes: frozenset[int]) -> None:
    """Raise ValidationError on the first reason the character cannot be copied."""
    level_cap = LEVEL_CAPS[target_expansion]
    if character.level > level_cap:
        raise ValidationError(f"{character.name}: level {character.level} is above the {target_expansion} cap of {level_cap}")
    if character.race not in target_races:
        raise ValidationError(f"{character.name}: race {character.race} is not part of the target DBC set")
    if character.class_id not in target_classes:
        raise ValidationError(f"{character.name}: class {character.class_id} is not part of the target DBC set")
    if character.online:
        raise ValidationError(f"{character.name}: the character is online in the source")


def require_target_ready(target_client: DatabaseClient, config: Config, character_name: str, account_name: str) -> TargetAccount:
    """Return the target account, refusing a missing account or a taken name."""
    account = require_target_account(target_client, config.target.realmd_db, account_name)
    existing = find_target_character(target_client, config.target.characters_db, character_name)
    require_free_target_name(character_name, existing)
    return account


def require_target_account(client: DatabaseClient, realmd_db: str, account_name: str) -> TargetAccount:
    """Return the target account, or raise ValidationError when the name does not exist."""
    rows = client.query(realmd_db, TARGET_ACCOUNT_QUERY.format(name_literal=sql_text_literal(account_name)))
    if not rows:
        raise ValidationError(f"no target account named {account_name!r}")
    account_id, username = rows[0]
    return TargetAccount(account_id=int(account_id), username=username)


def find_target_character(client: DatabaseClient, characters_db: str, character_name: str) -> ExistingTargetCharacter | None:
    """Return the target character using this name, if any."""
    rows = client.query(characters_db, TARGET_CHARACTER_QUERY.format(name_literal=sql_text_literal(character_name)))
    if not rows:
        return None
    guid, name = rows[0]
    return ExistingTargetCharacter(guid=int(guid), name=name)


def require_free_target_name(character_name: str, existing: ExistingTargetCharacter | None) -> None:
    """Raise ValidationError when another target character already holds the name."""
    if existing is None:
        return
    raise ValidationError(f"{character_name!r} already exists on the target as GUID {existing.guid}")


def gather_content(config: Config, source_client: DatabaseClient, target_client: DatabaseClient, subject: PlanSubject, account: TargetAccount) -> PlanContent:
    """Read every piece of reference data, schema fact and target choice the rules need."""
    source_character = read_source_character(source_client, config.source.characters_db, subject.character)
    used_ids_by_category = used_world_ids_by_category(source_character)
    source_world_catalog = read_world_catalog(source_client, config.source.world_db, used_ids_by_category)
    used_world_names_by_category = {
        category: world_category.names_by_id for category, world_category in source_world_catalog.categories.items()
    }
    source_catalog = merge_catalogs(
        read_dbc_catalog(config.source.dbc_path, config.source.expansion),
        source_world_catalog,
    )
    target_catalog = merge_catalogs(
        read_dbc_catalog(config.target.dbc_path, config.target.expansion),
        read_world_catalog(target_client, config.target.world_db, used_ids_by_category, used_world_names_by_category),
    )
    target_columns_by_table = read_column_names_by_table(target_client, config.target.characters_db, PLANNED_TABLES)
    target_tables = read_existing_tables(target_client, config.target.characters_db, PLANNED_TABLES)
    start_location = read_start_location(target_client, config.target.world_db, subject.character.race, subject.character.class_id)
    return PlanContent(
        source_character=source_character,
        source_catalog=source_catalog,
        target_catalog=target_catalog,
        character_row_target=CharacterRowTarget(
            columns=target_columns_by_table.get("characters", ()),
            account_id=account.account_id,
            start_location=start_location,
            expansion=config.target.expansion,
        ),
        target_columns_by_table=target_columns_by_table,
        talent_spells=read_talent_spell_ids(config.source.dbc_path / "Talent.dbc"),
        target_tables=target_tables,
        direction=direction_for(config.source.expansion, config.target.expansion),
    )


def assemble_plan(config: Config, subject: PlanSubject, account: TargetAccount, content: PlanContent, decisions: PlanDecisions) -> CharacterPlan:
    """Combine the read facts, the decisions and the report-only lists into one plan."""
    return CharacterPlan(
        character=subject.character,
        source_expansion=config.source.expansion,
        target_expansion=config.target.expansion,
        account=account,
        decisions=decisions,
        not_transferred=content.direction.not_transferred + titles_if_missing(content.character_row_target.columns),
        dropped_tables=content.direction.dropped_tables + tables_missing_from_target(PLANNED_TABLES, content.target_tables),
    )


def titles_if_missing(target_columns: tuple[str, ...]) -> tuple[NotTransferredCategory, ...]:
    """Return the Titles entry when the target characters table has no title columns."""
    if all(column_name in target_columns for column_name in TITLE_COLUMNS):
        return ()
    return (NotTransferredCategory("Titles", "knownTitles, chosenTitle; the target characters table has no title columns"),)


def tables_missing_from_target(planned_tables: tuple[str, ...], target_tables: frozenset[str]) -> tuple[DroppedTable, ...]:
    """Return a dropped-table row for every planned table the target does not have."""
    return tuple(
        DroppedTable(table_name, "the target characters database has no such table")
        for table_name in planned_tables
        if table_name not in target_tables
    )


def write_report_file(report_path: Path, report_text: str) -> None:
    """Write the report as UTF-8 with LF line endings, refusing a file that appears after the earlier check."""
    try:
        # Binary mode keeps Windows from turning LF into CRLF; apply compares the report as bytes.
        with report_path.open("xb") as report_file:
            report_file.write(report_text.encode("utf-8"))
    except FileExistsError as exc:
        raise ConfigError(f"{report_path}: report file already exists; refusing to overwrite it") from exc
    except OSError as exc:
        raise ConfigError(f"{report_path}: {exc.strerror or exc}") from exc


def summarise_character_plan(character_plan: CharacterPlan, report_path: Path) -> PlanSummary:
    """Count the plan for the terminal summary."""
    counts = character_plan.decisions.counts
    return PlanSummary(
        character_name=character_plan.character.name,
        source_guid=character_plan.character.guid,
        account_name=character_plan.account.username,
        report_path=report_path,
        kept=counts[Outcome.KEPT],
        mapped=counts[Outcome.MAPPED],
        dropped=counts[Outcome.DROPPED],
        reset=counts[Outcome.RESET],
    )


def _allowed_race_and_class_ids(stack: StackConfig) -> tuple[frozenset[int], frozenset[int]]:
    """Return the race and class IDs the target DBC set knows."""
    return _target_record_ids(stack, "ChrRaces.dbc"), _target_record_ids(stack, "ChrClasses.dbc")


def _target_record_ids(stack: StackConfig, dbc_file_name: str) -> frozenset[int]:
    return frozenset(read_record_ids(stack.dbc_path / dbc_file_name))
