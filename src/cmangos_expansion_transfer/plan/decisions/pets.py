from __future__ import annotations

from dataclasses import dataclass

from ...rows import TableRow
from ..character import SourceCharacter
from ..rows import CharacterPetRow, encode_action_bar
from .model import FieldChange, PlanDecisions, RowDecision, merge_decisions
from ..content import ContentCatalog
from .resolve import ReferenceDecision, record_name, resolve_reference
from .model import Outcome
from .reference_rows import ChildTableReference, decide_rows

PET_TABLES = ("character_pet", "character_pet_declinedname", "pet_spell", "pet_aura", "pet_spell_cooldown")
CHARACTER_PET_TABLE = "character_pet"

# The pet action bar holds ten slots, each a (type, action) pair. These types mark a spell; 0x07 marks a command.
PET_ACTION_BAR_SLOTS = 10
SPELL_ACTION_STATES = frozenset({0x01, 0x81, 0xC1})


@dataclass(frozen=True)
class ActionBarSlot:
    """One pet action-bar slot and the spell resolution it holds, when it holds one."""

    slot: int
    action_type: int
    action_id: int
    resolution: ReferenceDecision | None


@dataclass(frozen=True)
class PetChildRows:
    """The child rows one pet owns: its spells, auras, cooldowns and declined names."""

    spells: list
    auras: list
    cooldowns: list
    declined_names: list


def decide_pets(source: SourceCharacter, source_catalog: ContentCatalog, target_catalog: ContentCatalog) -> PlanDecisions:
    """Decide every pet: a lost creature entry takes the pet and its child rows with it."""
    child_rows_by_pet_id = _pet_child_rows(source)
    combined = merge_decisions(
        _decide_pet(pet, child_rows_by_pet_id[pet.id], source_catalog, target_catalog)
        for pet in source.pets
    )
    return PlanDecisions(decisions=combined.decisions, tables=PET_TABLES)


def _pet_child_rows(source: SourceCharacter) -> dict[int, PetChildRows]:
    """Group each pet's spell, aura, cooldown and declined-name rows under its pet ID."""
    spell_rows_by_pet_id = _rows_by_attribute(source.pet_spells, "guid")
    aura_rows_by_pet_id = _rows_by_attribute(source.pet_auras, "guid")
    cooldown_rows_by_pet_id = _rows_by_attribute(source.pet_cooldowns, "guid")
    declined_rows_by_pet_id = _rows_by_attribute(source.pet_declined_names, "id")
    return {
        pet.id: PetChildRows(
            spells=spell_rows_by_pet_id.get(pet.id, []),
            auras=aura_rows_by_pet_id.get(pet.id, []),
            cooldowns=cooldown_rows_by_pet_id.get(pet.id, []),
            declined_names=declined_rows_by_pet_id.get(pet.id, []),
        )
        for pet in source.pets
    }


def _rows_by_attribute(pet_rows: tuple[TableRow, ...], attribute_name: str) -> dict[int, list]:
    rows_by_pet_id: dict[int, list] = {}
    for row in pet_rows:
        rows_by_pet_id.setdefault(getattr(row, attribute_name), []).append(row)
    return rows_by_pet_id


def _decide_pet(
    pet: CharacterPetRow,
    child_rows: PetChildRows,
    source_catalog: ContentCatalog,
    target_catalog: ContentCatalog,
) -> PlanDecisions:
    """Decide one pet: its own row, then each kind of child row."""
    pet_resolution = resolve_reference("creature", pet.entry, source_catalog, target_catalog)
    if pet_resolution.outcome is Outcome.DROPPED:
        return _dropped_pet(pet, child_rows, source_catalog)
    action_bar_slots = _action_bar_slots(pet, source_catalog, target_catalog)
    return merge_decisions((
        PlanDecisions(decisions=(_pet_decision(pet, pet_resolution, action_bar_slots, source_catalog),)),
        _kept_pet_declined_rows(child_rows),
        _decide_pet_spell_rows(pet, child_rows.spells, "pet_spell", source_catalog, target_catalog),
        _decide_pet_spell_rows(pet, child_rows.auras, "pet_aura", source_catalog, target_catalog),
        _decide_pet_cooldown_rows(pet, child_rows.cooldowns, source_catalog),
    ))


def _dropped_pet(pet: CharacterPetRow, child_rows: PetChildRows, source_catalog: ContentCatalog) -> PlanDecisions:
    """Drop the pet row and every child row it takes with it."""
    return PlanDecisions(
        decisions=(
            RowDecision(
                table_name=CHARACTER_PET_TABLE,
                outcome=Outcome.DROPPED,
                source_id=pet.entry,
                source_name=record_name(source_catalog, "creature", pet.entry),
                note="with its spells and auras",
                category="creature",
            ),
            *_dropped_pet_children(child_rows, source_catalog),
        ),
        tables=PET_TABLES,
    )


def _dropped_pet_children(child_rows: PetChildRows, source_catalog: ContentCatalog) -> tuple[RowDecision, ...]:
    """Return one dropped decision for every child row the lost pet takes with it."""
    decisions = [
        RowDecision(
            table_name=table_name,
            outcome=Outcome.DROPPED,
            source_id=row.spell,
            source_name=record_name(source_catalog, "spell", row.spell),
            note="dropped with its pet",
            category="spell",
        )
        for table_name, rows in (
            ("pet_spell", child_rows.spells),
            ("pet_aura", child_rows.auras),
            ("pet_spell_cooldown", child_rows.cooldowns),
        )
        for row in rows
    ]
    decisions.extend(
        RowDecision(table_name="character_pet_declinedname", outcome=Outcome.DROPPED, note="dropped with its pet")
        for _ in child_rows.declined_names
    )
    return tuple(decisions)


def _action_bar_slots(pet: CharacterPetRow, source_catalog: ContentCatalog, target_catalog: ContentCatalog) -> tuple[ActionBarSlot, ...] | None:
    """Return the bar's slots with their spell resolutions, or `None` when it cannot be read."""
    action_bar_values = pet.abdata
    if action_bar_values is None:
        return None
    if not action_bar_values:
        return ()
    if len(action_bar_values) != PET_ACTION_BAR_SLOTS * 2:
        return None
    pairs = [(action_bar_values[index], action_bar_values[index + 1]) for index in range(0, len(action_bar_values), 2)]
    slots: list[ActionBarSlot] = []
    for slot, (action_type, action_id) in enumerate(pairs):
        resolution = None
        if action_type in SPELL_ACTION_STATES and action_id != 0:
            resolution = resolve_reference("spell", action_id, source_catalog, target_catalog)
        slots.append(ActionBarSlot(slot=slot, action_type=action_type, action_id=action_id, resolution=resolution))
    return tuple(slots)


def _pet_decision(pet: CharacterPetRow, pet_resolution: ReferenceDecision, action_bar_slots: tuple[ActionBarSlot, ...] | None, source_catalog: ContentCatalog) -> RowDecision:
    """Return the kept or mapped pet row with its adjusted action bar."""
    return RowDecision(
        table_name=CHARACTER_PET_TABLE,
        outcome=pet_resolution.outcome,
        source_id=pet.entry,
        source_name=record_name(source_catalog, "creature", pet.entry),
        target_id=pet_resolution.target_id,
        target_values=_pet_row(pet, pet_resolution, action_bar_slots),
        field_changes=_action_bar_changes(pet, action_bar_slots, source_catalog),
        note=f"pet {pet.name}",
        category="creature",
    )


def _pet_row(pet: CharacterPetRow, pet_resolution: ReferenceDecision, action_bar_slots: tuple[ActionBarSlot, ...] | None) -> dict[str, str | None]:
    """Return the pet row with its mapped creature and its adjusted action bar."""
    values: dict[str, str | None] = dict(pet)
    if pet_resolution.outcome is Outcome.MAPPED:
        values["entry"] = pet_resolution.target_id
    if "abdata" in values:
        values["abdata"] = encode_action_bar(_adjusted_action_bar(action_bar_slots))
    return values


def _action_bar_changes(pet: CharacterPetRow, slots: tuple[ActionBarSlot, ...] | None, source_catalog: ContentCatalog) -> tuple[FieldChange, ...]:
    """Return one field change per action-bar slot that was mapped or cleared."""
    if slots is None:
        return (FieldChange(
            column_names=("abdata",),
            note=f"pet {pet.name}: unreadable action bar reset to the default",
            old_values={"abdata": pet.values.get("abdata", "")},
            new_values={"abdata": ""},
        ),)
    changes: list[FieldChange] = []
    for action_bar_slot in slots:
        resolution = action_bar_slot.resolution
        if resolution is None or resolution.outcome is Outcome.KEPT:
            continue
        note = f"pet {pet.name}: action bar slot {action_bar_slot.slot}"
        changes.append(FieldChange(
            column_names=("abdata",),
            note=note if resolution.outcome is Outcome.MAPPED else f"{note} cleared",
            outcome=Outcome.MAPPED if resolution.outcome is Outcome.MAPPED else Outcome.RESET,
            old_values={"abdata": pet.values.get("abdata", "")},
            new_values={"abdata": encode_action_bar(_adjusted_action_bar(slots))},
            source_id=action_bar_slot.action_id,
            source_name=record_name(source_catalog, "spell", action_bar_slot.action_id),
            target_id=resolution.target_id,
        ))
    return tuple(changes)


def _adjusted_action_bar(slots: tuple[ActionBarSlot, ...] | None) -> tuple[int, ...]:
    """Return the bar with mapped spells renumbered and lost spells cleared."""
    if slots is None:
        return ()
    values: list[int] = []
    for action_bar_slot in slots:
        resolution = action_bar_slot.resolution
        if resolution is not None and resolution.outcome is Outcome.MAPPED:
            values.extend((action_bar_slot.action_type, resolution.target_id))
        elif resolution is not None and resolution.outcome is Outcome.DROPPED:
            values.extend((0, 0))
        else:
            values.extend((action_bar_slot.action_type, action_bar_slot.action_id))
    return tuple(values)


def _kept_pet_declined_rows(child_rows: PetChildRows) -> PlanDecisions:
    """Keep the pet's declined-name rows while the pet itself survives."""
    return PlanDecisions(
        decisions=tuple(
            RowDecision(table_name="character_pet_declinedname", outcome=Outcome.KEPT, target_values=dict(row))
            for row in child_rows.declined_names
        ),
        tables=("character_pet_declinedname",),
    )


def _decide_pet_spell_rows(
    pet: CharacterPetRow,
    rows: list,
    table_name: str,
    source_catalog: ContentCatalog,
    target_catalog: ContentCatalog,
) -> PlanDecisions:
    pet_spell_reference = ChildTableReference(table_name, "", "spell", "spell")
    return decide_rows(rows, pet_spell_reference, source_catalog, target_catalog, note=f"pet {pet['name']}")


def _decide_pet_cooldown_rows(pet: CharacterPetRow, rows: list, source_catalog: ContentCatalog) -> PlanDecisions:
    """Drop every pet spell cooldown: a copied pet starts without cooldowns."""
    return PlanDecisions(
        decisions=tuple(
            RowDecision(
                table_name="pet_spell_cooldown",
                outcome=Outcome.DROPPED,
                source_id=row.spell,
                source_name=record_name(source_catalog, "spell", row.spell),
                note=f"pet {pet.name}: cooldown not carried",
                category="spell",
            )
            for row in rows
        ),
        tables=("pet_spell_cooldown",),
    )
