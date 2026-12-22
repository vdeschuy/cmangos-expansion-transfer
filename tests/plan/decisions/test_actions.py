"""Tests for actions."""

import unittest

from tests.plan.decisions.support import *  # noqa: F401,F403

class ActionsTest(unittest.TestCase):
    def test_spells_items_and_macros_are_classified(self):
        source = make_source({"character_action": (
            {"button": "1", "action": "10", "type": "0"},
            {"button": "2", "action": "20", "type": "1"},
            {"button": "3", "action": "6948", "type": "128"},
            {"button": "4", "action": "5", "type": "64"},
            {"button": "5", "action": "999", "type": "128"},
        )})
        decisions = decide_actions(source, ACTION_SOURCE_INDEX, ACTION_TARGET_INDEX)
        self.assertEqual(decisions.kept_by_table["character_action"], 3)
        self.assertEqual(
            [(decision.outcome, decision.source_id, decision.source_name, decision.note) for decision in decisions.decisions if decision.outcome is not Outcome.KEPT],
            [
                (Outcome.DROPPED, 20, "Gone", "button 2"),
                (Outcome.DROPPED, 999, "", "button 5"),
            ],
        )
        self.assertEqual(
            decisions.written_rows,
            (
                RowToWrite("character_action", {"button": "1", "action": "10", "type": "0"}),
                RowToWrite("character_action", {"button": "3", "action": "6948", "type": "128"}),
                RowToWrite("character_action", {"button": "4", "action": "5", "type": "64"}),
            ),
        )

    def test_unknown_type_is_dropped_with_its_button(self):
        source = make_source({"character_action": ({"button": "7", "action": "1", "type": "192"},)})
        decisions = decide_actions(source, ACTION_SOURCE_INDEX, ACTION_TARGET_INDEX)
        self.assertEqual(decisions.kept_by_table["character_action"], 0)
        self.assertEqual(decisions.decisions[0].outcome, Outcome.DROPPED)
        self.assertIn("button 7", decisions.decisions[0].note)
        self.assertEqual(decisions.written_rows, ())

    def test_only_the_active_spec_action_bar_is_carried(self):
        source = SourceCharacter.from_tables(
            SUMMARY,
            {"activeSpec": "1"},
            {"character_action": (
                {"button": "1", "action": "10", "type": "0", "spec": "0"},
                {"button": "1", "action": "10", "type": "0", "spec": "1"},
                {"button": "2", "action": "6948", "type": "128", "spec": "1"},
                {"button": "3", "action": "20", "type": "0", "spec": "0"},
            )},
            inferred_column_types_by_table(),
        )
        decisions = decide_actions(source, ACTION_SOURCE_INDEX, ACTION_TARGET_INDEX)
        self.assertEqual(decisions.kept_by_table["character_action"], 2)
        dropped = [
            (decision.outcome, decision.source_id, decision.note)
            for decision in decisions.decisions
            if decision.outcome is Outcome.DROPPED
        ]
        self.assertEqual(dropped, [
            (Outcome.DROPPED, 10, "button 1: action bar spec 0 not carried"),
            (Outcome.DROPPED, 20, "button 3: action bar spec 0 not carried"),
        ])
        self.assertEqual([row.columns["button"] for row in decisions.written_rows], ["1", "2"])

    def test_a_source_without_active_spec_carries_spec_zero_rows(self):
        source = SourceCharacter.from_tables(
            SUMMARY,
            {"guid": "189"},
            {"character_action": (
                {"button": "1", "action": "10", "type": "0", "spec": "0"},
                {"button": "2", "action": "10", "type": "0", "spec": "1"},
            )},
            inferred_column_types_by_table(),
        )
        decisions = decide_actions(source, ACTION_SOURCE_INDEX, ACTION_TARGET_INDEX)
        self.assertEqual([decision.outcome for decision in decisions.decisions], [Outcome.KEPT, Outcome.DROPPED])

    def test_null_spec_values_are_treated_as_absent(self):
        source = SourceCharacter.from_tables(
            SUMMARY,
            {"guid": "189", "activeSpec": "NULL"},
            {"character_action": ({"button": "1", "action": "10", "type": "0", "spec": "NULL"},)},
            inferred_column_types_by_table(),
        )
        decisions = decide_actions(source, ACTION_SOURCE_INDEX, ACTION_TARGET_INDEX)
        self.assertEqual([decision.outcome for decision in decisions.decisions], [Outcome.KEPT])

    def test_an_inactive_spec_talent_row_is_dropped_by_the_spec_rule(self):
        source = SourceCharacter.from_tables(
            SUMMARY,
            {"guid": "189", "activeSpec": "1"},
            {"character_action": (
                {"button": "1", "action": "10", "type": "0", "spec": "0"},
                {"button": "2", "action": "10", "type": "0", "spec": "1"},
            )},
            inferred_column_types_by_table(),
        )
        decisions = decide_character(
            source,
            ACTION_SOURCE_INDEX,
            ACTION_TARGET_INDEX,
            CHARACTER_ROW_TARGET,
            TARGET_TABLES,
            talent_spells=frozenset({10}),
        )
        obvious = [
            (decision.outcome, decision.note)
            for decision in decisions.decisions
            if decision.table_name == "character_action"
        ]
        self.assertEqual(sorted(obvious), sorted([
            (Outcome.DROPPED, "button 1: action bar spec 0 not carried"),
            (Outcome.DROPPED, "button 2: talent removed"),
        ]))
