"""Tests for the direction modules."""

import unittest
from pathlib import Path

from cmangos_expansion_transfer.errors import ConfigError
from cmangos_expansion_transfer.expansion import Expansion
from cmangos_expansion_transfer.plan.directions import direction_for
from cmangos_expansion_transfer.validate import SUPPORTED_PAIRS


class DirectionTest(unittest.TestCase):
    def test_the_tbc_to_classic_direction_owns_its_reasons(self):
        direction = direction_for(Expansion.TBC, Expansion.CLASSIC)
        reasons = [dropped_table.reason for dropped_table in direction.dropped_tables]
        self.assertIn("TBC instance bindings", reasons)
        self.assertIn("Guild and arena", [category.label for category in direction.not_transferred])

    def test_the_classic_to_tbc_direction_owns_its_reasons(self):
        direction = direction_for(Expansion.CLASSIC, Expansion.TBC)
        self.assertEqual((direction.source_expansion, direction.target_expansion), (Expansion.CLASSIC, Expansion.TBC))
        dropped_tables = {dropped_table.table_name: dropped_table.reason for dropped_table in direction.dropped_tables}
        self.assertIn("no TBC equivalent", dropped_tables["character_forgotten_skills"])
        labels = [category.label for category in direction.not_transferred]
        self.assertIn("Guild", labels)
        self.assertIn("Honor and rank", labels)
        self.assertTrue(all(category.note for category in direction.not_transferred))

    def test_the_tbc_to_wotlk_direction_owns_its_reasons(self):
        direction = direction_for(Expansion.TBC, Expansion.WOTLK)
        self.assertEqual((direction.source_expansion, direction.target_expansion), (Expansion.TBC, Expansion.WOTLK))
        dropped_tables = {dropped_table.table_name: dropped_table.reason for dropped_table in direction.dropped_tables}
        self.assertIn("TBC instance bindings", dropped_tables["character_instance"])
        labels = [category.label for category in direction.not_transferred]
        self.assertIn("Guild and arena", labels)
        self.assertIn("Pet loyalty and training", labels)
        self.assertTrue(all(category.note for category in direction.not_transferred))

    def test_the_wotlk_to_tbc_direction_owns_its_reasons(self):
        direction = direction_for(Expansion.WOTLK, Expansion.TBC)
        self.assertEqual((direction.source_expansion, direction.target_expansion), (Expansion.WOTLK, Expansion.TBC))
        dropped_tables = {dropped_table.table_name: dropped_table.reason for dropped_table in direction.dropped_tables}
        self.assertIn("WotLK instance bindings", dropped_tables["character_instance"])
        labels = [category.label for category in direction.not_transferred]
        self.assertIn("Guild and arena", labels)
        self.assertIn("WotLK systems", labels)
        self.assertTrue(all(category.note for category in direction.not_transferred))

    def test_directions_and_supported_pairs_match(self):
        for source_expansion in Expansion:
            for target_expansion in Expansion:
                pair = (source_expansion, target_expansion)
                with self.subTest(source=source_expansion, target=target_expansion):
                    if pair in SUPPORTED_PAIRS:
                        direction = direction_for(*pair)
                        self.assertEqual((direction.source_expansion, direction.target_expansion), pair)
                    else:
                        with self.assertRaises(ConfigError):
                            direction_for(*pair)

    def test_a_pair_nobody_wrote_is_refused_with_both_names(self):
        with self.assertRaises(ConfigError) as caught:
            direction_for(Expansion.CLASSIC, Expansion.WOTLK)
        self.assertIn("classic", str(caught.exception))
        self.assertIn("wotlk", str(caught.exception))

    def test_the_shared_plan_model_names_no_expansion(self):
        source = (Path(__file__).resolve().parents[2] / "src/cmangos_expansion_transfer/plan/model.py").read_text(encoding="utf-8").lower()
        for expansion in Expansion:
            self.assertNotIn(expansion, source)


if __name__ == "__main__":
    unittest.main()
