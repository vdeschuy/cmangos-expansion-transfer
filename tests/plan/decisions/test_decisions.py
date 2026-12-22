"""Tests for the row decision and its derived views."""

import unittest

from cmangos_expansion_transfer.plan.decisions import FieldChange, PlanDecisions, RowDecision, merge_decisions
from cmangos_expansion_transfer.plan.decisions import Outcome


def kept(table_name: str = "character_spell", source_id: int = 100) -> RowDecision:
    return RowDecision(table_name=table_name, outcome=Outcome.KEPT, source_id=source_id, target_values={"spell": "100"})


def mapped(table_name: str = "character_spell") -> RowDecision:
    return RowDecision(
        table_name=table_name,
        outcome=Outcome.MAPPED,
        source_id=200,
        target_id=201,
        target_values={"spell": "201"},
    )


def dropped(table_name: str = "character_spell") -> RowDecision:
    return RowDecision(table_name=table_name, outcome=Outcome.DROPPED, source_id=300, note="lost")


class RowDecisionTest(unittest.TestCase):
    def test_a_reset_is_not_a_row_outcome(self):
        with self.assertRaises(ValueError):
            RowDecision(table_name="character_spell", outcome=Outcome.RESET)

    def test_a_dropped_row_carries_no_values(self):
        with self.assertRaises(ValueError):
            RowDecision(table_name="character_spell", outcome=Outcome.DROPPED, target_values={"spell": "1"})

    def test_a_written_row_needs_its_values(self):
        with self.assertRaises(ValueError):
            RowDecision(table_name="character_spell", outcome=Outcome.KEPT)

    def test_a_mapped_row_needs_its_target_id(self):
        with self.assertRaises(ValueError):
            RowDecision(table_name="character_spell", outcome=Outcome.MAPPED, target_values={"spell": "1"})


class PlanDecisionsTest(unittest.TestCase):
    def test_the_written_rows_come_from_the_kept_and_mapped_decisions(self):
        plan = PlanDecisions(decisions=(kept(), mapped(), dropped()))
        self.assertEqual(
            [(row.table_name, row.columns) for row in plan.written_rows],
            [("character_spell", {"spell": "100"}), ("character_spell", {"spell": "201"})],
        )

    def test_the_kept_rows_are_counted_per_table(self):
        plan = PlanDecisions(decisions=(kept(), kept(table_name="character_aura"), mapped(), dropped()))
        self.assertEqual(plan.kept_by_table, {"character_spell": 1, "character_aura": 1})

    def test_a_considered_table_is_listed_even_with_no_kept_rows(self):
        plan = PlanDecisions(decisions=(), tables=("character_spell_cooldown",))
        self.assertEqual(plan.kept_by_table, {"character_spell_cooldown": 0})

    def test_the_counts_include_field_changes(self):
        reset = FieldChange(column_names=("creatorGuid",), note="creatorGuid cleared")
        plan = PlanDecisions(decisions=(kept(), mapped(), dropped(), RowDecision(
            table_name="characters",
            outcome=Outcome.KEPT,
            target_values={"guid": "1"},
            field_changes=(reset, reset),
        )))
        self.assertEqual(plan.counts, {Outcome.KEPT: 2, Outcome.MAPPED: 1, Outcome.DROPPED: 1, Outcome.RESET: 2})

    def test_a_mapped_field_change_is_not_counted_as_a_mapped_row(self):
        change = FieldChange(("abdata",), "bar slot mapped", outcome=Outcome.MAPPED, source_id=20, source_name="Claw", target_id=21)
        plan = PlanDecisions(decisions=(RowDecision(
            table_name="character_pet",
            outcome=Outcome.KEPT,
            target_values={"id": "1"},
            field_changes=(change,),
        ),))
        self.assertEqual(plan.counts[Outcome.MAPPED], 0)
        self.assertEqual(plan.counts[Outcome.KEPT], 1)
        self.assertEqual((change.source_id, change.source_name, change.target_id), (20, "Claw", 21))

    def test_the_written_row_does_not_alias_the_decision_values(self):
        values = {"spell": "100"}
        decision = RowDecision(table_name="character_spell", outcome=Outcome.KEPT, target_values=values)
        values["spell"] = "999"
        self.assertEqual(PlanDecisions(decisions=(decision,)).written_rows[0].columns, {"spell": "100"})

    def test_merging_keeps_the_order(self):
        first = PlanDecisions(decisions=(kept(),))
        second = PlanDecisions(decisions=(mapped(), dropped()))
        merged = merge_decisions((first, second))
        self.assertEqual([decision.outcome for decision in merged.decisions], [Outcome.KEPT, Outcome.MAPPED, Outcome.DROPPED])


if __name__ == "__main__":
    unittest.main()
