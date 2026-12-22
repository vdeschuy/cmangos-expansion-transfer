"""Tests for talents."""

import unittest

from tests.plan.decisions.support import *  # noqa: F401,F403

class TalentsTest(unittest.TestCase):
    def test_a_learned_talent_and_its_button_are_dropped(self):
        source = make_source({
            "character_spell": ({"spell": "10"}, {"spell": "13750"}),
            "character_action": ({"button": "1", "action": "13750", "type": "0"},),
        })
        decisions = decide_character(source, SOURCE_INDEX, TARGET_INDEX, CHARACTER_ROW_TARGET, TARGET_TABLES, frozenset({13750}))
        notes = {(decision.table_name, decision.source_id, decision.note) for decision in decisions.decisions if decision.outcome is Outcome.DROPPED}
        self.assertIn(("character_spell", 13750, "talent removed; the point is free again"), notes)
        self.assertIn(("character_action", 13750, "button 1: talent removed"), notes)
        self.assertEqual(decisions.kept_by_table["character_spell"], 1)
        self.assertFalse(any(row.table_name == "character_spell" and row.columns["spell"] == "13750" for row in decisions.written_rows))
        self.assertEqual([row for row in decisions.written_rows if row.table_name == "character_action"], [])

    def test_a_spell_that_is_not_a_talent_is_kept(self):
        source = make_source({"character_spell": ({"spell": "10"},)})
        decisions = decide_character(source, SOURCE_INDEX, TARGET_INDEX, CHARACTER_ROW_TARGET, TARGET_TABLES, frozenset({13750}))
        self.assertEqual(decisions.kept_by_table["character_spell"], 1)
        self.assertEqual([row.columns["spell"] for row in decisions.written_rows if row.table_name == "character_spell"], ["10"])
