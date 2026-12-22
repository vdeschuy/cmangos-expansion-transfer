"""Tests for character row."""

import unittest

from tests.plan.decisions.support import *  # noqa: F401,F403
from cmangos_expansion_transfer.plan.decisions.character_row import CHARACTER_ROW_RESETS, CHARACTER_ROW_RESET_NOTES, TRAVEL_COLUMNS

class CharacterRowResetCoverageTest(unittest.TestCase):
    def test_every_reset_value_appears_in_a_sentence(self):
        noted = {column for column_names, _ in CHARACTER_ROW_RESET_NOTES for column in column_names}
        self.assertEqual(set(CHARACTER_ROW_RESETS) - noted - set(TRAVEL_COLUMNS), set())


class CharacterRowTest(unittest.TestCase):
    def test_the_static_resets_are_always_reported(self):
        source = SourceCharacter.from_tables(SUMMARY, {}, {}, inferred_column_types_by_table())
        decisions = decide_character_row(source, CHARACTER_SOURCE_INDEX, CHARACTER_TARGET_INDEX, CHARACTER_ROW_TARGET)
        self.assertEqual(decisions.kept_by_table, {"characters": 1, "character_homebind": 1})
        self.assertTrue(all(change.outcome is Outcome.RESET for change in decisions.field_changes))
        self.assertEqual(len(decisions.field_changes), len(CHARACTER_ROW_RESET_NOTES) + 2)

    def test_a_watched_faction_value_is_never_resolved(self):
        source = SourceCharacter.from_tables(SUMMARY, {"watchedFaction": "72"}, {}, inferred_column_types_by_table())
        decisions = decide_character_row(source, CHARACTER_SOURCE_INDEX, CHARACTER_TARGET_INDEX, CHARACTER_ROW_TARGET)
        self.assertEqual(len(decisions.field_changes), len(CHARACTER_ROW_RESET_NOTES) + 2)

    def test_a_chosen_title_is_not_looked_up_as_a_title_record(self):
        source = SourceCharacter.from_tables(SUMMARY, {"chosenTitle": "99"}, {}, inferred_column_types_by_table())
        decisions = decide_character_row(source, CHARACTER_SOURCE_INDEX, CHARACTER_TARGET_INDEX, CHARACTER_ROW_TARGET)
        self.assertEqual(len(decisions.field_changes), len(CHARACTER_ROW_RESET_NOTES) + 2)

    def test_a_kept_ammo_entry_produces_no_entry(self):
        source = SourceCharacter.from_tables(SUMMARY, {"ammoId": "6948"}, {}, inferred_column_types_by_table())
        decisions = decide_character_row(source, CHARACTER_SOURCE_INDEX, CHARACTER_TARGET_INDEX, CHARACTER_ROW_TARGET)
        self.assertEqual(len(decisions.field_changes), len(CHARACTER_ROW_RESET_NOTES) + 2)

    def test_an_ammo_entry_absent_from_the_target_is_reset(self):
        source = SourceCharacter.from_tables(SUMMARY, {"ammoId": "999"}, {}, inferred_column_types_by_table())
        decisions = decide_character_row(source, CHARACTER_SOURCE_INDEX, CHARACTER_TARGET_INDEX, CHARACTER_ROW_TARGET)
        self.assertEqual(len(decisions.field_changes), len(CHARACTER_ROW_RESET_NOTES) + 3)
        ammo = next(change for change in decisions.field_changes if change.note == "ammo reset to 0")
        self.assertEqual((ammo.outcome, ammo.source_id, ammo.source_name), (Outcome.RESET, 999, ""))

    def test_the_character_row_keeps_source_columns_and_applies_the_resets(self):
        source = SourceCharacter.from_tables(SUMMARY, {
            "guid": "189",
            "account": "26",
            "name": "Roshkosh",
            "level": "60",
            "watchedFaction": "72",
            "chosenTitle": "99",
            "ammoId": "6948",
            "health": "4321",
            "position_x": "1",
        }, {}, inferred_column_types_by_table())
        decisions = decide_character_row(source, CHARACTER_SOURCE_INDEX, CHARACTER_TARGET_INDEX, CHARACTER_ROW_TARGET)
        columns = decisions.written_rows[0].columns
        self.assertEqual(columns["guid"], "189")
        self.assertEqual(columns["account"], 25)
        self.assertEqual(columns["name"], "Roshkosh")
        self.assertEqual(columns["level"], "60")
        self.assertEqual(columns["watchedFaction"], "4294967295")
        self.assertEqual(columns["health"], "2147483647")
        self.assertEqual(columns["position_x"], "-6240.32")
        self.assertEqual(columns["map"], "0")
        self.assertEqual(columns["ammoId"], 6948)
        self.assertIsNone(columns["deleteDate"])
        self.assertNotIn("chosenTitle", columns)

    def test_a_classic_character_row_omits_honor_columns_and_leaves_tbc_defaults(self):
        target_columns = (
            *CHARACTER_COLUMNS,
            "totalHonorPoints", "todayHonorPoints", "yesterdayHonorPoints",
            "totalKills", "todayKills", "yesterdayKills", "chosenTitle", "knownTitles",
        )
        target = CharacterRowTarget(columns=target_columns, account_id=25, start_location=START_LOCATION, expansion=Expansion.TBC)
        source = SourceCharacter.from_tables(SUMMARY, {
            "guid": "189",
            "account": "26",
            "name": "Roshkosh",
            "level": "60",
            "honor_highest_rank": "5",
            "honor_standing": "1234",
            "stored_honor_rating": "5.5",
            "stored_dishonorable_kills": "2",
            "stored_honorable_kills": "10",
        }, {}, inferred_column_types_by_table())
        decisions = decide_character_row(source, CHARACTER_SOURCE_INDEX, CHARACTER_TARGET_INDEX, target)
        columns = decisions.written_rows[0].columns
        for column_name in ("honor_highest_rank", "honor_standing", "stored_honor_rating", "stored_dishonorable_kills", "stored_honorable_kills"):
            self.assertNotIn(column_name, columns)
        self.assertEqual(columns["arenaPoints"], "0")
        self.assertEqual(columns["dungeon_difficulty"], "0")
        for column_name in ("totalHonorPoints", "todayHonorPoints", "yesterdayHonorPoints", "totalKills", "todayKills", "yesterdayKills", "chosenTitle", "knownTitles"):
            self.assertNotIn(column_name, columns)

    def test_an_ammo_entry_that_cannot_be_resolved_becomes_zero(self):
        source = SourceCharacter.from_tables(SUMMARY, {"ammoId": "999"}, {}, inferred_column_types_by_table())
        decisions = decide_character_row(source, CHARACTER_SOURCE_INDEX, CHARACTER_TARGET_INDEX, CHARACTER_ROW_TARGET)
        self.assertEqual(decisions.written_rows[0].columns["ammoId"], 0)

    def test_the_hearth_row_uses_the_start_location(self):
        source = SourceCharacter.from_tables(SUMMARY, {}, {}, inferred_column_types_by_table())
        decisions = decide_character_row(source, CHARACTER_SOURCE_INDEX, CHARACTER_TARGET_INDEX, CHARACTER_ROW_TARGET)
        homebind_row = decisions.written_rows[1]
        self.assertEqual(homebind_row.table_name, "character_homebind")
        self.assertEqual(
            homebind_row.columns,
            {"guid": 189, "map": "0", "zone": "1", "position_x": "-6240.32", "position_y": "331.033", "position_z": "382.758"},
        )


class StartLocationTest(unittest.TestCase):
    def test_the_target_start_location_is_named_in_both_resets(self):
        source = SourceCharacter.from_tables(SUMMARY, {}, {}, inferred_column_types_by_table())
        decisions = decide_character_row(source, CHARACTER_SOURCE_INDEX, CHARACTER_TARGET_INDEX, CHARACTER_ROW_TARGET)
        expected = "map 0, zone 1, (-6240.32, 331.033, 382.758), facing 0"
        notes = [change.note for change in decisions.field_changes]
        self.assertIn(f"position and travel reset to {expected}", notes)
        homebind = next(decision for decision in decisions.decisions if decision.table_name == "character_homebind")
        self.assertEqual(len(homebind.field_changes), 1)
        self.assertEqual(homebind.field_changes[0].note, f"hearth set to {expected}")
