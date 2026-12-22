"""Tests for reference rows."""

import unittest

from tests.plan.decisions.support import *  # noqa: F401,F403

class ReferenceRowsTest(unittest.TestCase):
    def test_kept_rows_are_counted_and_the_rest_itemised(self):
        source = make_source({"character_spell": ({"spell": "10"}, {"spell": "20"}, {"spell": "30"})})
        decisions = decide_reference_rows(source, SOURCE_INDEX, TARGET_INDEX)
        self.assertEqual(decisions.kept_by_table["character_spell"], 1)
        self.assertEqual(
            [(decision.outcome, decision.source_id, decision.source_name, decision.target_id) for decision in decisions.decisions],
            [
                (Outcome.KEPT, 10, "Fireball", 10),
                (Outcome.MAPPED, 20, "Old Name", 21),
                (Outcome.DROPPED, 30, "Gone", None),
            ],
        )

    def test_kept_and_mapped_rows_are_the_rows_to_write(self):
        source = make_source({"character_spell": ({"spell": "10", "active": "1"}, {"spell": "20"}, {"spell": "30"})})
        decisions = decide_reference_rows(source, SOURCE_INDEX, TARGET_INDEX)
        self.assertEqual(
            decisions.written_rows,
            (
                RowToWrite("character_spell", {"spell": "10", "active": "1"}),
                RowToWrite("character_spell", {"spell": 21}),
            ),
        )

    def test_a_dropped_reference_writes_no_row(self):
        source = make_source({"character_spell": ({"spell": "30"},)})
        decisions = decide_reference_rows(source, SOURCE_INDEX, TARGET_INDEX)
        self.assertEqual(decisions.written_rows, ())

    def test_each_table_gets_its_own_kept_count(self):
        source = make_source({
            "character_spell": ({"spell": "10"},),
            "character_reputation": ({"faction": "72"},),
        })
        decisions = decide_reference_rows(source, SOURCE_INDEX, TARGET_INDEX)
        self.assertEqual(
            decisions.kept_by_table,
            {
                "character_spell": 1,
                "character_aura": 0,
                "character_reputation": 1,
                "character_queststatus": 0,
                "character_queststatus_daily": 0,
                "character_queststatus_weekly": 0,
                "character_queststatus_monthly": 0,
            },
        )
        self.assertEqual([decision.outcome for decision in decisions.decisions], [Outcome.KEPT, Outcome.KEPT])

    def test_quest_rows_are_classified(self):
        source = make_source({"character_queststatus": ({"quest": "1"}, {"quest": "2"})})
        decisions = decide_reference_rows(source, SOURCE_INDEX, TARGET_INDEX)
        self.assertEqual(decisions.kept_by_table["character_queststatus"], 1)
        self.assertEqual(
            [(decision.outcome, decision.source_id) for decision in decisions.decisions],
            [(Outcome.KEPT, 1), (Outcome.DROPPED, 2)],
        )

    def test_tables_without_rows_are_still_counted(self):
        decisions = decide_reference_rows(make_source({}), SOURCE_INDEX, TARGET_INDEX)
        self.assertEqual(decisions.decisions, ())
        self.assertEqual(set(decisions.kept_by_table), {child_table_reference.table_name for child_table_reference in CHILD_TABLE_REFERENCES})
