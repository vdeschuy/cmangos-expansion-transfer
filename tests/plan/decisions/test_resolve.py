"""Tests for reference resolution."""

import unittest

from tests.plan.decisions.support import *  # noqa: F401,F403

class RecordNameTest(unittest.TestCase):
    def test_a_known_record_returns_its_name(self):
        catalog = spell_index({10}, {10: "Fireball"})
        self.assertEqual(record_name(catalog, "spell", 10), "Fireball")

    def test_an_unknown_record_or_category_returns_an_empty_string(self):
        catalog = spell_index({10}, {10: "Fireball"})
        self.assertEqual(record_name(catalog, "spell", 99), "")
        self.assertEqual(record_name(catalog, "item", 10), "")


class ResolveSourceIdTest(unittest.TestCase):
    def test_same_id_and_name_is_kept(self):
        source_catalog = spell_index({10}, {10: "Fireball"})
        target_catalog = spell_index({10}, {10: "Fireball"})
        self.assertEqual(resolve_reference("spell", 10, source_catalog, target_catalog), ReferenceDecision(Outcome.KEPT, 10))

    def test_same_id_with_another_name_maps_by_target_name(self):
        source_catalog = spell_index({10}, {10: "Fireball"})
        target_catalog = spell_index({10, 15}, {10: "Frostbolt", 15: "Fireball"})
        self.assertEqual(resolve_reference("spell", 10, source_catalog, target_catalog), ReferenceDecision(Outcome.MAPPED, 15))

    def test_absent_id_maps_by_unique_name(self):
        source_catalog = spell_index({50}, {50: "Fireball"})
        target_catalog = spell_index({10}, {10: "Fireball"})
        self.assertEqual(resolve_reference("spell", 50, source_catalog, target_catalog), ReferenceDecision(Outcome.MAPPED, 10))

    def test_ambiguous_name_is_dropped(self):
        source_catalog = spell_index({30}, {30: "Ambiguous"})
        target_catalog = spell_index({40, 41}, {40: "Ambiguous", 41: "Ambiguous"})
        self.assertEqual(resolve_reference("spell", 30, source_catalog, target_catalog), ReferenceDecision(Outcome.DROPPED))

    def test_unknown_name_is_dropped(self):
        source_catalog = spell_index({60}, {60: "Gone"})
        target_catalog = spell_index({10}, {10: "Fireball"})
        self.assertEqual(resolve_reference("spell", 60, source_catalog, target_catalog), ReferenceDecision(Outcome.DROPPED))

    def test_category_without_names_keeps_the_same_id(self):
        source_catalog = make_catalog(ids_by_category={"enchant": frozenset({100})}, names_by_category={})
        target_catalog = make_catalog(ids_by_category={"enchant": frozenset({100})}, names_by_category={})
        self.assertEqual(resolve_reference("enchant", 100, source_catalog, target_catalog), ReferenceDecision(Outcome.KEPT, 100))

    def test_category_without_names_drops_a_missing_id(self):
        source_catalog = make_catalog(ids_by_category={"enchant": frozenset({200})}, names_by_category={})
        target_catalog = make_catalog(ids_by_category={"enchant": frozenset({100})}, names_by_category={})
        self.assertEqual(resolve_reference("enchant", 200, source_catalog, target_catalog), ReferenceDecision(Outcome.DROPPED))

    def test_unnamed_record_in_a_named_category_is_kept_by_id(self):
        source_catalog = make_catalog(ids_by_category={"spell": frozenset({42})}, names_by_category={"spell": {}})
        target_catalog = make_catalog(ids_by_category={"spell": frozenset({42})}, names_by_category={"spell": {}})
        self.assertEqual(resolve_reference("spell", 42, source_catalog, target_catalog), ReferenceDecision(Outcome.KEPT, 42))

    def test_empty_name_is_treated_as_no_name(self):
        source_catalog = make_catalog(ids_by_category={"spell": frozenset({42})}, names_by_category={"spell": {42: ""}})
        target_catalog = make_catalog(ids_by_category={"spell": frozenset({43})}, names_by_category={"spell": {43: ""}})
        self.assertEqual(resolve_reference("spell", 42, source_catalog, target_catalog), ReferenceDecision(Outcome.DROPPED))
