from __future__ import annotations

from dataclasses import dataclass

from ...rows import TableRow


def decode_action_bar(stored: str) -> tuple[int, ...] | None:
    """Turn the stored bar into its integers, or None when a token is not a number."""
    try:
        return tuple(int(token) for token in stored.split())
    except ValueError:
        return None


def encode_action_bar(slots) -> str:
    """Turn the bar's integers back into the stored string."""
    return " ".join(str(value) for value in slots)


@dataclass(frozen=True)
class CharacterPetRow(TableRow):
    table_name = "character_pet"

    decoders = {"abdata": decode_action_bar}

    id: int | None = None
    entry: int | None = None
    owner: int | None = None
    name: str | None = None
    abdata: tuple[int, ...] | None = None


@dataclass(frozen=True)
class CharacterPetDeclinednameRow(TableRow):
    table_name = "character_pet_declinedname"

    id: int | None = None
    owner: int | None = None


@dataclass(frozen=True)
class PetSpellRow(TableRow):
    table_name = "pet_spell"

    guid: int | None = None
    spell: int | None = None


@dataclass(frozen=True)
class PetAuraRow(TableRow):
    table_name = "pet_aura"

    guid: int | None = None
    spell: int | None = None


@dataclass(frozen=True)
class PetSpellCooldownRow(TableRow):
    table_name = "pet_spell_cooldown"

    guid: int | None = None
    spell: int | None = None
