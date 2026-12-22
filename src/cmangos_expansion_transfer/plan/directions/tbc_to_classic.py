from __future__ import annotations

from ..model import DroppedTable, NotTransferredCategory
from ...expansion import Expansion
from .base import TransferDirection

DROPPED_TABLES = (
    DroppedTable("corpse", "usually on a TBC map that Classic does not have"),
    DroppedTable("character_battleground_data", "live server state for a battleground that does not exist in Classic"),
    DroppedTable("character_instance", "TBC instance bindings"),
    DroppedTable("character_social", "friends are source GUIDs with no meaning in the target"),
    DroppedTable("pvpstats_players", "the battleground rows it references are global, and the history has no Classic meaning"),
    DroppedTable("character_stats", "written for external tools only; the core recalculates stats on login"),
)

NOT_TRANSFERRED = (
    NotTransferredCategory("Guild and arena", "guild, guild_*, arena_team, arena_team_member, arena_team_stats, petition, petition_sign"),
    NotTransferredCategory("Group", "groups, group_member, group_instance"),
    NotTransferredCategory("Mail and auction", "mail, mail_items, auction"),
    NotTransferredCategory("Account-level", "account_data, account_instances_entered, character_tutorial"),
    NotTransferredCategory("Talents", "learned talents; their spells, auras and action buttons are dropped, so every talent point is free again"),
    NotTransferredCategory("Server state", "everything else, including world, instance*, respawns, saved_variables, ahbot_items, gm_*, bugreport and the version table"),
)

DIRECTION = TransferDirection(
    source_expansion=Expansion.TBC,
    target_expansion=Expansion.CLASSIC,
    dropped_tables=DROPPED_TABLES,
    not_transferred=NOT_TRANSFERRED,
)
