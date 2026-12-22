"""Tests for cooldowns."""

import unittest

from tests.plan.decisions.support import *  # noqa: F401,F403

class CooldownsTest(unittest.TestCase):
    def test_every_character_cooldown_is_dropped_and_named(self):
        source = make_source({"character_spell_cooldown": ({"SpellId": "10"},)})
        decisions = decide_cooldowns(source, SOURCE_INDEX)
        self.assertEqual(decisions.kept_by_table, {"character_spell_cooldown": 0})
        self.assertEqual(
            decisions.decisions,
            (RowDecision(
                table_name="character_spell_cooldown",
                outcome=Outcome.DROPPED,
                source_id=10,
                source_name="Fireball",
                note="cooldown not carried",
                category="spell",
            ),),
        )
