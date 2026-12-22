"""Tests for the Markdown report."""

import unittest

from cmangos_expansion_transfer.expansion import Expansion
from cmangos_expansion_transfer.plan.character import CharacterSummary
from cmangos_expansion_transfer.plan.decisions import FieldChange, PlanDecisions, RowDecision
from cmangos_expansion_transfer.plan import CharacterPlan, TargetAccount
from cmangos_expansion_transfer.plan.decisions import Outcome
from cmangos_expansion_transfer.plan.report import render_report

SUMMARY = CharacterSummary(guid=189, name="Roshkosh", account=26, level=60, race=7, class_id=4, online=False)
ACCOUNT = TargetAccount(account_id=3, username="admin")


def make_plan(decisions=(), tables=("character_spell",)) -> CharacterPlan:
    return CharacterPlan(
        character=SUMMARY,
        source_expansion=Expansion.TBC,
        target_expansion=Expansion.CLASSIC,
        account=ACCOUNT,
        decisions=PlanDecisions(decisions=tuple(decisions), tables=tuple(tables)),
    )


def kept(table_name: str, count: int = 1) -> tuple[RowDecision, ...]:
    return tuple(
        RowDecision(table_name, Outcome.KEPT, target_values={"guid": str(index)})
        for index in range(count)
    )


class RenderReportTest(unittest.TestCase):
    def test_the_header_names_the_character_the_account_and_the_target(self):
        report = render_report(make_plan())
        self.assertIn("- Character: Roshkosh (source GUID 189), level 60, race 7, class 4", report)
        self.assertIn("- Source expansion: tbc", report)
        self.assertIn("- Target expansion: classic, account `admin` (id 3)", report)

    def test_the_summary_counts_every_decision(self):
        reset = FieldChange(("watchedFaction",), "watched faction cleared")
        decisions = (
            RowDecision("character_spell", Outcome.KEPT, target_values={"spell": "10"}, field_changes=(reset,)),
            RowDecision("character_spell", Outcome.KEPT, target_values={"spell": "11"}),
            RowDecision("character_spell", Outcome.MAPPED, source_id=20, target_id=21, target_values={"spell": "21"}),
            RowDecision("item_instance", Outcome.DROPPED, source_id=999),
        )
        report = render_report(make_plan(decisions=decisions, tables=("character_spell",)))
        summary = report.split("## Summary", 1)[1].split("##", 1)[0]
        self.assertIn("| Kept | 2 |", summary)
        self.assertIn("| Mapped | 1 |", summary)
        self.assertIn("| Dropped | 1 |", summary)
        self.assertIn("| Reset | 1 |", summary)

    def test_kept_rows_are_listed_per_table_in_name_order(self):
        decisions = kept("character_spell", 2) + kept("character_action", 1) + kept("pet_spell", 0)
        report = render_report(make_plan(decisions=decisions, tables=("character_spell", "character_action", "pet_spell")))
        table = report.split("## Kept rows per table", 1)[1].split("##", 1)[0]
        self.assertIn("| character_action | 1 |", table)
        self.assertIn("| character_spell | 2 |", table)
        self.assertIn("| pet_spell | 0 |", table)
        self.assertLess(table.index("character_action"), table.index("character_spell"))

    def test_a_mapped_row_shows_both_ids_and_its_name(self):
        decision = RowDecision("character_spell", Outcome.MAPPED, source_id=10, source_name="Fireball", target_id=15, target_values={"spell": "15"})
        report = render_report(make_plan(decisions=(decision,)))
        self.assertIn("| character_spell | 10 | Fireball | 15 |", report)

    def test_dropped_rows_are_sorted_by_their_content(self):
        alpha = RowDecision("character_spell", Outcome.DROPPED, source_id=10, source_name="Alpha", note="note")
        beta = RowDecision("character_spell", Outcome.DROPPED, source_id=10, source_name="Beta", note="note")
        rendered = render_report(make_plan(decisions=(beta, alpha)))
        self.assertLess(rendered.index("Alpha"), rendered.index("Beta"))

    def test_a_field_change_is_itemised_under_its_own_table(self):
        decision = RowDecision("item_instance", Outcome.KEPT, source_id=6948, source_name="Hearthstone", target_values={"guid": "1"}, field_changes=(
            FieldChange(("creatorGuid",), "creatorGuid cleared", source_id=6948, source_name="Hearthstone"),
        ))
        report = render_report(make_plan(decisions=(decision,)))
        self.assertIn("| item_instance | 6948 | Hearthstone | creatorGuid cleared |", report)

    def test_the_same_plan_renders_the_same_text_twice(self):
        plan = make_plan()
        self.assertEqual(render_report(plan), render_report(plan))


class FixedReportTest(unittest.TestCase):
    def test_a_fixed_plan_renders_exactly_this_markdown(self):
        plan = CharacterPlan(
            character=SUMMARY,
            source_expansion=Expansion.TBC,
            target_expansion=Expansion.CLASSIC,
            account=ACCOUNT,
            decisions=PlanDecisions(
                decisions=(
                    RowDecision("character_spell", Outcome.MAPPED, source_id=20, source_name="Claw", target_id=21, target_values={"guid": "1", "spell": "21"}),
                    RowDecision("item_instance", Outcome.DROPPED, source_id=999, source_name="Gone"),
                    RowDecision("character_spell", Outcome.KEPT, source_id=10, target_values={"guid": "2", "spell": "10"}),
                ),
                tables=("character_spell",),
            ),
            dropped_tables=(),
            not_transferred=(),
        )
        expected = """# Character copy plan

- Character: Roshkosh (source GUID 189), level 60, race 7, class 4
- Source expansion: tbc
- Target expansion: classic, account `admin` (id 3)

## Summary

| Outcome | Rows |
|---|---|
| Kept | 1 |
| Mapped | 1 |
| Dropped | 1 |
| Reset | 0 |

## Kept rows per table

| Table | Rows |
|---|---|
| character_spell | 1 |

## Mapped rows

| Table | ID | Name | Target ID |
|---|---|---|---|
| character_spell | 20 | Claw | 21 |

## Dropped rows

| Table | ID | Name | Note |
|---|---|---|---|
| item_instance | 999 | Gone |  |

## Dropped tables

None.

## Reset rows

None.

## Not transferred


"""
        self.assertEqual(render_report(plan), expected)


if __name__ == "__main__":
    unittest.main()
