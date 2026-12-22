"""Tests for the canonical plan digest and the golden decision snapshot."""

import json
import os
import unittest
from pathlib import Path

from cmangos_expansion_transfer.expansion import Expansion
from cmangos_expansion_transfer.plan.character import CharacterSummary
from cmangos_expansion_transfer.plan.decisions import FieldChange, PlanDecisions, RowDecision
from cmangos_expansion_transfer.plan.model import CharacterPlan, TargetAccount
from cmangos_expansion_transfer.plan.decisions import Outcome

from tests.snapshots.digest import digest_plan, digest_plan_text
from tests.snapshots.fixture_character import build_fixture_plan

GOLDEN_PATH = Path(__file__).with_name("golden_decisions.json")

SUMMARY = CharacterSummary(guid=189, name="Fixture", account=26, level=60, race=7, class_id=4, online=False)
ACCOUNT = TargetAccount(account_id=25, username="ADMIN")


def make_plan(decisions=(), tables=("character_spell",)) -> CharacterPlan:
    return CharacterPlan(
        character=SUMMARY,
        source_expansion=Expansion.TBC,
        target_expansion=Expansion.CLASSIC,
        account=ACCOUNT,
        decisions=PlanDecisions(decisions=tuple(decisions), tables=tuple(tables)),
    )


def make_decision(outcome: Outcome, note: str = "", table_name: str = "character_spell", **kwargs) -> RowDecision:
    return RowDecision(
        table_name=table_name,
        outcome=outcome,
        source_id=13750,
        source_name="Adrenaline Rush",
        note=note,
        **kwargs,
    )


def kept(table_name: str, count: int = 1, values: dict | None = None) -> tuple[RowDecision, ...]:
    return tuple(
        RowDecision(table_name, Outcome.KEPT, target_values=values or {"guid": str(index)})
        for index in range(count)
    )


class DigestPlanTest(unittest.TestCase):
    def test_the_report_counts_are_recorded(self):
        reset = FieldChange(("creatorGuid",), "creatorGuid cleared")
        plan = make_plan(
            decisions=(
                *kept("character_spell", 2),
                *kept("characters", 1),
                make_decision(Outcome.MAPPED, target_id=21, target_values={"spell": "21"}),
                make_decision(Outcome.DROPPED, note="lost"),
                RowDecision("item_instance", Outcome.KEPT, target_values={"guid": "9"}, field_changes=(reset,)),
            ),
            tables=("character_spell", "characters", "item_instance"),
        )
        digest = digest_plan(plan)
        self.assertEqual(digest["counts"], {"kept": 4, "mapped": 1, "dropped": 1, "reset": 1})
        self.assertEqual(digest["kept_by_table"], {"character_spell": 2, "characters": 1, "item_instance": 1})

    def test_the_character_identity_is_recorded(self):
        digest = digest_plan(make_plan())
        self.assertEqual(digest["character"], {
            "name": "Fixture", "guid": 189, "account": 26, "level": 60, "race": 7, "class_id": 4,
        })

    def test_the_order_of_rows_and_entries_does_not_change_the_digest(self):
        first = make_plan(decisions=(
            make_decision(Outcome.DROPPED, "one"),
            make_decision(Outcome.DROPPED, "two"),
            RowDecision("characters", Outcome.KEPT, target_values={"guid": "1", "name": "a"}),
            RowDecision("characters", Outcome.KEPT, target_values={"guid": "2", "name": "b"}),
        ), tables=("character_spell", "characters"))
        second = make_plan(decisions=(
            make_decision(Outcome.DROPPED, "two"),
            make_decision(Outcome.DROPPED, "one"),
            RowDecision("characters", Outcome.KEPT, target_values={"name": "b", "guid": "2"}),
            RowDecision("characters", Outcome.KEPT, target_values={"name": "a", "guid": "1"}),
        ), tables=("character_spell", "characters"))
        self.assertEqual(digest_plan(first), digest_plan(second))

    def test_a_changed_note_changes_the_table_digest(self):
        before = digest_plan(make_plan(decisions=(make_decision(Outcome.DROPPED, "talent removed"),)))
        after = digest_plan(make_plan(decisions=(make_decision(Outcome.DROPPED, "talent cleared"),)))
        self.assertNotEqual(before["tables"], after["tables"])

    def test_none_and_the_word_none_are_different_values(self):
        as_none = digest_plan(make_plan(decisions=kept("characters", 1, {"deleteDate": None})))
        as_text = digest_plan(make_plan(decisions=kept("characters", 1, {"deleteDate": "None"})))
        self.assertNotEqual(as_none["tables"], as_text["tables"])

    def test_a_number_and_its_text_are_different_values(self):
        as_number = digest_plan(make_plan(decisions=kept("characters", 1, {"level": 60})))
        as_text = digest_plan(make_plan(decisions=kept("characters", 1, {"level": "60"})))
        self.assertNotEqual(as_number["tables"], as_text["tables"])

    def test_the_text_form_is_sorted_json(self):
        text = digest_plan_text(make_plan())
        self.assertEqual(json.loads(text)["character"]["name"], "Fixture")
        self.assertTrue(text.endswith("\n"))


class FixtureCoverageTest(unittest.TestCase):
    def test_the_fixture_reaches_every_rule(self):
        plan = build_fixture_plan()
        digest = digest_plan(plan)
        self.assertEqual(set(digest["counts"]), {"kept", "mapped", "dropped", "reset"})
        for decision in digest["counts"].values():
            self.assertGreater(decision, 0)
        for table_name in (
            "characters", "character_homebind", "character_spell", "character_aura", "character_action",
            "character_spell_cooldown", "character_reputation", "character_skills", "character_queststatus",
            "item_instance", "character_inventory", "item_loot", "item_text", "character_gifts",
            "character_pet", "pet_spell", "character_pet_declinedname", "character_account_data",
        ):
            self.assertIn(table_name, digest["tables"])

    def test_the_fixture_does_not_depend_on_an_absent_table(self):
        digest = digest_plan(build_fixture_plan())
        self.assertNotIn("character_declinedname", digest["tables"])
        self.assertNotIn("character_declinedname", digest["kept_by_table"])


class PlanInvariantTest(unittest.TestCase):
    def test_every_written_row_comes_from_a_kept_or_mapped_decision(self):
        plan = build_fixture_plan()
        counts = plan.decisions.counts
        self.assertEqual(counts[Outcome.KEPT] + counts[Outcome.MAPPED], len(plan.decisions.written_rows))
        for decision in plan.decisions.decisions:
            if decision.outcome is Outcome.DROPPED:
                self.assertIsNone(decision.target_values)
            else:
                self.assertIsNotNone(decision.target_values)


class GoldenSnapshotTest(unittest.TestCase):
    def test_the_fixture_plan_matches_the_golden_file(self):
        actual_text = digest_plan_text(build_fixture_plan())
        if os.environ.get("REFRESH_SNAPSHOT") == "1":
            GOLDEN_PATH.write_text(actual_text, encoding="utf-8")
            self.skipTest("golden file rewritten")
        if not GOLDEN_PATH.exists():
            self.fail(f"{GOLDEN_PATH.name} is missing; create it with REFRESH_SNAPSHOT=1")
        differences = _differences(json.loads(GOLDEN_PATH.read_text(encoding="utf-8")), json.loads(actual_text))
        self.assertEqual(
            differences,
            [],
            "the plan's decisions changed:\n" + "\n".join(differences) + "\nRerun with REFRESH_SNAPSHOT=1 only if the change is intended.",
        )


def _differences(expected: dict, actual: dict) -> list[str]:
    differences = []
    for section in ("character", "counts", "kept_by_table"):
        if expected[section] != actual[section]:
            differences.append(f"{section}: expected {expected[section]}, got {actual[section]}")
    expected_tables = expected["tables"]
    actual_tables = actual["tables"]
    for table_name in sorted(set(expected_tables) | set(actual_tables)):
        if expected_tables.get(table_name) != actual_tables.get(table_name):
            differences.append(f"table {table_name}: its decisions changed")
    return differences


if __name__ == "__main__":
    unittest.main()
