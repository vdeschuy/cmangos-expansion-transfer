from __future__ import annotations

from ..model import DroppedTable, NotTransferredCategory
from ...expansion import Expansion
from .base import TransferDirection

DROPPED_TABLES = (
    DroppedTable("corpse", "the copy lands at the TBC starting location instead"),
    DroppedTable("character_battleground_data", "live server state for a battleground"),
    DroppedTable("character_instance", "WotLK instance bindings refer to saved instances that are not copied"),
    DroppedTable("character_social", "friends are source GUIDs with no meaning in the target"),
    DroppedTable("pvpstats_players", "the battleground rows it references are global, and the history is not copied"),
    DroppedTable("character_stats", "written for external tools only; the core recalculates stats on login"),
)

NOT_TRANSFERRED = (
    NotTransferredCategory("Guild and arena", "guild, guild_*, arena_team, arena_team_member, arena_team_stats, petition, petition_sign"),
    NotTransferredCategory("Group", "groups, group_member, group_instance"),
    NotTransferredCategory("Mail and auction", "mail, mail_items, auction"),
    NotTransferredCategory("Account-level", "account_data, account_instances_entered, character_tutorial"),
    NotTransferredCategory("Talents", "learned talents; their spells, auras and action buttons are dropped, so every talent point is free again"),
    NotTransferredCategory(
        "WotLK systems",
        "character_achievement, character_achievement_progress, character_glyphs, character_talent, character_equipmentsets, "
        "character_battleground_random, calendar_events, calendar_invites, and the WotLK-only fields knownCurrencies, power6, power7, "
        "specCount, activeSpec, character_action.spec, character_queststatus.itemcount5/6, item_instance.text and playedTime",
    ),
    NotTransferredCategory("Server state", "everything else, including world, instance*, respawns, saved_variables, ahbot_items, gm_*, bugreport and the version table"),
)

DIRECTION = TransferDirection(
    source_expansion=Expansion.WOTLK,
    target_expansion=Expansion.TBC,
    dropped_tables=DROPPED_TABLES,
    not_transferred=NOT_TRANSFERRED,
)
