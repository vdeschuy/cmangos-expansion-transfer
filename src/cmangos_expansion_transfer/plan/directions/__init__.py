from __future__ import annotations

from ...errors import ConfigError
from ...expansion import Expansion
from . import classic_to_tbc, tbc_to_classic, tbc_to_wotlk, wotlk_to_tbc
from .base import TransferDirection

__all__ = ("TransferDirection", "direction_for")

DIRECTIONS = (
    classic_to_tbc.DIRECTION,
    tbc_to_classic.DIRECTION,
    tbc_to_wotlk.DIRECTION,
    wotlk_to_tbc.DIRECTION,
)


def direction_for(source_expansion: Expansion, target_expansion: Expansion) -> TransferDirection:
    """Return the direction module's content, or refuse a pair nobody wrote."""
    for direction in DIRECTIONS:
        if direction.source_expansion is source_expansion and direction.target_expansion is target_expansion:
            return direction
    raise ConfigError(f"no transfer direction from {source_expansion.value!r} to {target_expansion.value!r}")
