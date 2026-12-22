"""Tests for pets."""

import unittest

from tests.plan.decisions.support import *  # noqa: F401,F403

class PetsTest(unittest.TestCase):
    def test_a_lost_pet_takes_its_spells_and_auras_with_it(self):
        source = make_source({
            "character_pet": (
                {"id": "12", "entry": "100", "name": "Boar"},
                {"id": "13", "entry": "500", "name": "Wolf"},
            ),
            "pet_spell": ({"guid": "12", "spell": "10"}, {"guid": "12", "spell": "20"}),
            "pet_aura": ({"guid": "12", "spell": "30"},),
        })
        decisions = decide_pets(source, PET_SOURCE_INDEX, PET_TARGET_INDEX)
        self.assertEqual(decisions.kept_by_table, {"character_pet": 1, "character_pet_declinedname": 0, "pet_spell": 1, "pet_aura": 0, "pet_spell_cooldown": 0})
        self.assertEqual(
            decisions.written_rows,
            (
                RowToWrite("character_pet", {"id": "12", "entry": "100", "name": "Boar"}),
                RowToWrite("pet_spell", {"guid": "12", "spell": "10"}),
            ),
        )
        self.assertEqual(
            [(d.outcome, d.table_name, d.source_id, d.source_name, d.note) for d in decisions.decisions if d.outcome is not Outcome.KEPT],
            [
                (Outcome.DROPPED, "pet_spell", 20, "Claw", "pet Boar"),
                (Outcome.DROPPED, "pet_aura", 30, "Growl", "pet Boar"),
                (Outcome.DROPPED, "character_pet", 500, "Wolf", "with its spells and auras"),
            ],
        )


class PetCooldownTest(unittest.TestCase):
    def test_a_pet_cooldown_is_dropped_and_named_with_its_pet(self):
        source = make_source({
            "character_pet": ({"id": "12", "entry": "100", "name": "Boar"},),
            "pet_spell_cooldown": ({"guid": "12", "spell": "30"},),
        })
        decisions = decide_pets(source, PET_SOURCE_INDEX, PET_TARGET_INDEX)
        self.assertEqual(decisions.kept_by_table["pet_spell_cooldown"], 0)
        self.assertEqual(
            [(d.outcome, d.source_id, d.source_name, d.note) for d in decisions.decisions if d.outcome is not Outcome.KEPT],
            [(Outcome.DROPPED, 30, "Growl", "pet Boar: cooldown not carried")],
        )


class PetActionBarTest(unittest.TestCase):
    def test_a_kept_spell_and_a_command_slot_produce_no_entries(self):
        source = make_source({"character_pet": ({"id": "12", "entry": "100", "name": "Boar", "abdata": make_action_bar(("1", "10"), ("7", "1"))},)})
        decisions = decide_pets(source, PET_SOURCE_INDEX, PET_TARGET_INDEX)
        self.assertEqual(decisions.field_changes, ())
        self.assertEqual(decisions.written_rows[0].columns["abdata"], make_action_bar(("1", "10"), ("7", "1")))

    def test_a_lost_spell_clears_its_slot(self):
        source = make_source({"character_pet": ({"id": "12", "entry": "100", "name": "Boar", "abdata": make_action_bar(("1", "10"), ("129", "999"))},)})
        decisions = decide_pets(source, PET_SOURCE_INDEX, PET_TARGET_INDEX)
        self.assertEqual(
            [(change.outcome, change.source_id, change.note) for change in decisions.field_changes],
            [(Outcome.RESET, 999, "pet Boar: action bar slot 1 cleared")],
        )
        self.assertEqual(decisions.written_rows[0].columns["abdata"], make_action_bar(("1", "10"), ("0", "0")))

    def test_a_mapped_spell_keeps_its_slot_with_the_target_id(self):
        source_catalog = make_catalog(
            ids_by_category={"creature": frozenset({100}), "spell": frozenset({20})},
            names_by_category={"creature": {100: "Boar"}, "spell": {20: "Claw"}},
        )
        target_catalog = make_catalog(
            ids_by_category={"creature": frozenset({100}), "spell": frozenset({21})},
            names_by_category={"creature": {100: "Boar"}, "spell": {21: "Claw"}},
        )
        source = make_source({"character_pet": ({"id": "12", "entry": "100", "name": "Boar", "abdata": make_action_bar(("193", "20"))},)})
        decisions = decide_pets(source, source_catalog, target_catalog)
        self.assertEqual(
            [(change.outcome, change.source_id, change.source_name, change.target_id, change.note) for change in decisions.field_changes],
            [(Outcome.MAPPED, 20, "Claw", 21, "pet Boar: action bar slot 0")],
        )
        self.assertEqual(decisions.written_rows[0].columns["abdata"], make_action_bar(("193", "21")))

    def test_a_non_numeric_token_resets_the_bar_and_keeps_the_stored_text(self):
        source = make_source({"character_pet": ({"id": "12", "entry": "100", "name": "Boar", "abdata": make_action_bar(("1", "10"), ("x", "y"))},)})
        decisions = decide_pets(source, PET_SOURCE_INDEX, PET_TARGET_INDEX)
        self.assertEqual(
            [(change.outcome, change.note) for change in decisions.field_changes],
            [(Outcome.RESET, "pet Boar: unreadable action bar reset to the default")],
        )
        self.assertEqual(decisions.field_changes[0].old_values["abdata"], make_action_bar(("1", "10"), ("x", "y")))

    def test_an_unreadable_bar_is_reset_to_the_default(self):
        source = make_source({"character_pet": ({"id": "12", "entry": "100", "name": "Boar", "abdata": "1 10"},)})
        decisions = decide_pets(source, PET_SOURCE_INDEX, PET_TARGET_INDEX)
        self.assertEqual(
            [(change.outcome, change.note) for change in decisions.field_changes],
            [(Outcome.RESET, "pet Boar: unreadable action bar reset to the default")],
        )
        self.assertEqual(decisions.written_rows[0].columns["abdata"], "")


class PetDeclinedNameTest(unittest.TestCase):
    def test_a_kept_pet_counts_its_declined_name_row(self):
        source = make_source({
            "character_pet": ({"id": "12", "entry": "100", "name": "Boar"},),
            "character_pet_declinedname": ({"id": "12", "owner": "189"},),
        })
        decisions = decide_pets(source, PET_SOURCE_INDEX, PET_TARGET_INDEX)
        self.assertEqual(decisions.kept_by_table["character_pet_declinedname"], 1)

    def test_a_dropped_pet_takes_its_declined_name_row_with_it(self):
        source = make_source({
            "character_pet": ({"id": "13", "entry": "500", "name": "Wolf"},),
            "character_pet_declinedname": ({"id": "13", "owner": "189"},),
        })
        decisions = decide_pets(source, PET_SOURCE_INDEX, PET_TARGET_INDEX)
        self.assertEqual(decisions.kept_by_table["character_pet_declinedname"], 0)
