from __future__ import annotations

from dataclasses import dataclass

from ..character import SourceCharacter
from .model import FieldChange, PlanDecisions, RowDecision
from ...rows import Value
from ..content import ContentCatalog
from .resolve import record_name, resolve_reference
from .model import Outcome
from ..start_location import StartLocation
from ...expansion import Expansion

# Above every maximum, so the server clamps health and powers to the real maximum on load.
FULL_HEALTH_AND_POWER = "2147483647"

CHARACTER_ROW_RESETS = {
    "trans_x": "0",
    "trans_y": "0",
    "trans_z": "0",
    "trans_o": "0",
    "transguid": "0",
    "taxi_path": "",
    "taximask": "",
    "health": FULL_HEALTH_AND_POWER,
    "power1": FULL_HEALTH_AND_POWER,
    "power2": FULL_HEALTH_AND_POWER,
    "power3": FULL_HEALTH_AND_POWER,
    "power4": FULL_HEALTH_AND_POWER,
    "power5": FULL_HEALTH_AND_POWER,
    "online": "0",
    "is_logout_resting": "0",
    "rest_bonus": "0",
    "cinematic": "0",
    "drunk": "0",
    "dungeon_difficulty": "0",
    "playerFlags": "0",
    "logout_time": "0",
    "death_expire_time": "0",
    "resettalents_cost": "0",
    "resettalents_time": "0",
    "grantableLevels": "0",
    # The column is unsigned; -1 is stored as its 32-bit value, as the core does.
    "watchedFaction": "4294967295",
    "equipmentCache": "",
    "arenaPoints": "0",
    "deleteInfos_Account": None,
    "deleteInfos_Name": None,
    # NULL marks a live character; 0 would look deleted since 1970 and the core deletes it at startup.
    "deleteDate": None,
    "at_login": "0",
    "extra_flags": "0",
}

TRAVEL_COLUMNS = (
    "position_x", "position_y", "position_z", "map", "orientation", "zone",
    "taxi_path", "taximask", "trans_x", "trans_y", "trans_z", "trans_o", "transguid",
)

CHARACTER_ROW_RESET_NOTES = (
    (("health", "power1", "power2", "power3", "power4", "power5"), "health and power restored to full"),
    (("online", "playerFlags", "logout_time", "is_logout_resting", "rest_bonus", "cinematic", "drunk", "dungeon_difficulty"), "session state cleared"),
    (("watchedFaction",), "watched faction cleared (no watched reputation)"),
    (("resettalents_cost", "resettalents_time"), "talent reset cost and time cleared"),
    (("death_expire_time",), "death timer cleared"),
    (("arenaPoints",), "arena points cleared"),
    (("equipmentCache",), "equipment cache cleared"),
    (("grantableLevels",), "recruit-a-friend levels cleared"),
    (("deleteInfos_Account", "deleteInfos_Name", "deleteDate"), "deleted-character info cleared"),
    (("at_login",), "at_login flags cleared"),
    (("extra_flags",), "extra flags cleared"),
)

@dataclass(frozen=True)
class CharacterColumnReference:
    """A characters column that holds one reference ID and the report label for a reset."""

    column_name: str
    field_name: str
    category: str
    label: str

CHARACTER_COLUMN_REFERENCES = (
    CharacterColumnReference("ammoId", "ammo_id", "item", "ammo reset to 0"),
)

@dataclass(frozen=True)
class CharacterRowTarget:
    """What the target decides about the character row: its columns, its account and its start location."""

    columns: tuple[str, ...]
    account_id: int
    start_location: StartLocation
    expansion: Expansion = Expansion.CLASSIC


def decide_character_row(source: SourceCharacter, source_catalog: ContentCatalog, target_catalog: ContentCatalog, target: CharacterRowTarget) -> PlanDecisions:
    """Decide the character row's resets, its single-record reference and its hearth."""
    character_row = {} if source.character is None else source.character.values
    target_values = _character_row_values(character_row, target)
    field_changes = _character_row_field_changes(character_row, target_values, target.start_location)
    field_changes += _reference_changes(source, target_values, source_catalog, target_catalog)
    return PlanDecisions(
        decisions=(
            _character_row_decision(source, target_values, field_changes),
            _homebind_decision(source, target.start_location),
        ),
        tables=("characters", "character_homebind"),
    )


def _character_row_values(character_row: dict[str, str], target: CharacterRowTarget) -> dict[str, str | None]:
    """Keep the source columns the target has, then apply the resets it can hold."""
    target_values: dict[str, str | None] = {column_name: value for column_name, value in character_row.items() if column_name in target.columns}
    resets: dict[str, Value] = {**CHARACTER_ROW_RESETS, **_start_location_resets(target.start_location), "account": target.account_id}
    for column_name, value in resets.items():
        if column_name in target.columns:
            target_values[column_name] = value
    return target_values


def _start_location_resets(start_location: StartLocation) -> dict[str, str]:
    return {
        "position_x": start_location.position_x,
        "position_y": start_location.position_y,
        "position_z": start_location.position_z,
        "map": start_location.map_id,
        "orientation": start_location.orientation,
        "zone": start_location.zone_id,
    }


def _character_row_field_changes(character_row: dict[str, str], target_values: dict[str, str | None], start_location: StartLocation) -> tuple[FieldChange, ...]:
    """Return the reset of position and travel, then one change per grouped note."""
    changes = [_reset_field_change(character_row, target_values, TRAVEL_COLUMNS, f"position and travel reset to {start_location.description}")]
    for column_names, note in CHARACTER_ROW_RESET_NOTES:
        changes.append(_reset_field_change(character_row, target_values, column_names, note))
    return tuple(changes)


def _reset_field_change(character_row: dict[str, str], target_values: dict[str, str | None], column_names: tuple[str, ...], note: str) -> FieldChange:
    """Return the change for one group of columns, with the values present on each side."""
    return FieldChange(
        column_names=column_names,
        note=note,
        old_values={column_name: character_row[column_name] for column_name in column_names if column_name in character_row},
        new_values={column_name: target_values[column_name] for column_name in column_names if column_name in target_values},
    )


def _reference_changes(source: SourceCharacter, target_values: dict[str, str | None], source_catalog: ContentCatalog, target_catalog: ContentCatalog) -> tuple[FieldChange, ...]:
    """Resolve each referenced column in place and return the changes it made."""
    changes: list[FieldChange] = []
    for column_reference in CHARACTER_COLUMN_REFERENCES:
        if column_reference.column_name not in target_values:
            continue
        current_ammo = getattr(source.character, column_reference.field_name, None) or 0
        value, change = _decide_character_field(column_reference, current_ammo, source_catalog, target_catalog)
        target_values[column_reference.column_name] = value
        if change is not None:
            changes.append(change)
    return tuple(changes)


def _decide_character_field(
    column_reference: CharacterColumnReference,
    record_id: int,
    source_catalog: ContentCatalog,
    target_catalog: ContentCatalog,
) -> tuple[str, FieldChange | None]:
    """Return the column's final value and the change when the value moves or is cleared."""
    current_value = record_id
    if record_id in (0, 0xFFFFFFFF):  # 0 and -1 mean "no value" in these columns
        return current_value, None
    resolution = resolve_reference(column_reference.category, record_id, source_catalog, target_catalog)
    if resolution.outcome is Outcome.KEPT:
        return current_value, None
    mapped = resolution.outcome is Outcome.MAPPED
    final_value = resolution.target_id if mapped else 0
    change = FieldChange(
        column_names=(column_reference.column_name,),
        note=column_reference.label,
        outcome=Outcome.MAPPED if mapped else Outcome.RESET,
        old_values={column_reference.column_name: current_value},
        new_values={column_reference.column_name: final_value},
        source_id=record_id,
        source_name=record_name(source_catalog, column_reference.category, record_id),
        target_id=resolution.target_id,
    )
    return final_value, change


def _character_row_decision(source: SourceCharacter, target_values: dict[str, str | None], field_changes: tuple[FieldChange, ...]) -> RowDecision:
    """Return the kept characters row with its resets and reference change."""
    return RowDecision(
        table_name="characters",
        outcome=Outcome.KEPT,
        source_id=source.summary.guid,
        source_name=source.summary.name,
        target_values=target_values,
        field_changes=field_changes,
        category="character",
    )


def _homebind_decision(source: SourceCharacter, start_location: StartLocation) -> RowDecision:
    """Return the kept homebind row with its hearth change."""
    homebind = {"guid": source.summary.guid, **_homebind_row(start_location)}
    return RowDecision(
        table_name="character_homebind",
        outcome=Outcome.KEPT,
        source_id=source.summary.guid,
        source_name=source.summary.name,
        target_values=homebind,
        field_changes=(FieldChange(
            column_names=("map", "zone", "position_x", "position_y", "position_z"),
            note=f"hearth set to {start_location.description}",
            new_values=dict(homebind),
        ),),
        category="character",
    )


def _homebind_row(start_location: StartLocation) -> dict[str, str]:
    return {
        "map": start_location.map_id,
        "zone": start_location.zone_id,
        "position_x": start_location.position_x,
        "position_y": start_location.position_y,
        "position_z": start_location.position_z,
    }
