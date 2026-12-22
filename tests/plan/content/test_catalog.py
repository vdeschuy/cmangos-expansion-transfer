"""Tests for content catalog."""

import unittest

from tests.plan.content.support import *  # noqa: F401,F403

class NameIndexTest(unittest.TestCase):
    def test_a_name_maps_to_every_id_that_carries_it(self):
        catalog = make_catalog(
            ids_by_category={"spell": frozenset({10, 11, 12})},
            names_by_category={"spell": {10: "Fireball", 11: "Fireball", 12: ""}},
        )
        self.assertEqual(catalog.categories["spell"].ids_by_name, {"Fireball": (10, 11)})


class MergeContentCatalogesTest(unittest.TestCase):
    def test_keeps_every_category(self):
        spells = make_catalog(ids_by_category={"spell": frozenset({10})}, names_by_category={"spell": {10: "Fireball"}})
        items = make_catalog(ids_by_category={"item": frozenset({6948})}, names_by_category={"item": {6948: "Hearthstone"}})
        merged = merge_catalogs(spells, items)
        self.assertEqual(
            {category: references.record_ids for category, references in merged.categories.items()},
            {"spell": frozenset({10}), "item": frozenset({6948})},
        )
        self.assertEqual(merged.categories["item"].names_by_id, {6948: "Hearthstone"})
