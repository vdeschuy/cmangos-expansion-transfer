"""Tests for the pipeline steps and the messages they raise."""

import unittest

from cmangos_expansion_transfer.errors import ValidationError
from cmangos_expansion_transfer.expansion import Expansion
from cmangos_expansion_transfer.plan.character import CharacterSummary
from cmangos_expansion_transfer.plan.build import PlanSubject, require_eligible

SUMMARY = CharacterSummary(guid=189, name="Roshkosh", account=26, level=60, race=7, class_id=4, online=False)


class RequireEligibleTest(unittest.TestCase):
    def test_a_level_above_the_cap_names_the_character_and_the_cap(self):
        subject = PlanSubject(character=SUMMARY.__class__(**{**SUMMARY.__dict__, "level": 70}), target_expansion=Expansion.CLASSIC, target_races=frozenset({7}), target_classes=frozenset({4}))
        with self.assertRaises(ValidationError) as caught:
            require_eligible(subject)
        self.assertIn("Roshkosh", str(caught.exception))
        self.assertIn("cap of 60", str(caught.exception))

    def test_an_online_character_is_refused(self):
        subject = PlanSubject(character=SUMMARY.__class__(**{**SUMMARY.__dict__, "online": True}), target_expansion=Expansion.CLASSIC, target_races=frozenset({7}), target_classes=frozenset({4}))
        with self.assertRaises(ValidationError) as caught:
            require_eligible(subject)
        self.assertIn("online", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
