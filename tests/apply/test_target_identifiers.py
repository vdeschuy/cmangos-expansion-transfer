"""Tests for allocating and applying the copy's identifiers."""

import unittest

from cmangos_expansion_transfer.apply.target_identifiers import TargetIdentifiers, allocate_identifiers, apply_identifiers
from cmangos_expansion_transfer.errors import ValidationError
from cmangos_expansion_transfer.plan.decisions import RowToWrite

class FakeClient:
    def __init__(self, maximums, missing_tables=()):
        self.maximums = maximums
        self.missing_tables = missing_tables
        self.queries = []

    def query(self, database, sql):
        self.queries.append(sql)
        if "SELECT (SELECT" not in sql:
            raise AssertionError(sql)
        for table_name in self.missing_tables:
            if f"FROM {table_name}" in sql:
                raise AssertionError(f"query references missing table {table_name}: {sql}")
        return [[self.maximums["characters"], self.maximums["item_instance"], self.maximums["item_text"], self.maximums["character_pet"]]]


def item_rows(*guids) -> tuple[RowToWrite, ...]:
    return tuple(RowToWrite("item_instance", {"guid": guid, "owner_guid": "189"}) for guid in guids)


def text_rows(*ids) -> tuple[RowToWrite, ...]:
    return tuple(RowToWrite("item_text", {"id": text_id, "text": "Gift"}) for text_id in ids)


def pet_rows(*ids) -> tuple[RowToWrite, ...]:
    return tuple(RowToWrite("character_pet", {"id": pet_id, "owner": "189"}) for pet_id in ids)


def make_identifiers() -> TargetIdentifiers:
    return TargetIdentifiers(
        source_guid=189,
        character=501,
        items={11: 901, 12: 902},
        item_texts={31: 41},
        pets={5: 8},
    )


class AllocateIdentifiersTest(unittest.TestCase):
    def test_each_space_starts_after_its_current_maximum(self):
        rows = item_rows("11", "12") + text_rows("31") + pet_rows("5")
        client = FakeClient({"characters": "500", "item_instance": "900", "item_text": "40", "character_pet": "7"})
        identifiers = allocate_identifiers(client, "classiccharacters", 189, rows)
        self.assertEqual(identifiers.character, 501)
        self.assertEqual(identifiers.items, {11: 901, 12: 902})
        self.assertEqual(identifiers.item_texts, {31: 41})
        self.assertEqual(identifiers.pets, {5: 8})

    def test_an_empty_table_starts_at_one(self):
        client = FakeClient({"characters": "0", "item_instance": "0", "item_text": "0", "character_pet": "0"})
        identifiers = allocate_identifiers(client, "classiccharacters", 189, pet_rows("9"))
        self.assertEqual(identifiers.character, 1)
        self.assertEqual(identifiers.pets, {9: 1})

    def test_the_maxima_are_read_in_one_query(self):
        client = FakeClient({"characters": "0", "item_instance": "0", "item_text": "0", "character_pet": "0"})
        allocate_identifiers(client, "classiccharacters", 189, item_rows("11"))
        self.assertEqual(len(client.queries), 1)

    def test_item_text_maximum_is_not_read_when_no_text_rows_are_written(self):
        client = FakeClient(
            {"characters": "0", "item_instance": "0", "item_text": "0", "character_pet": "0"},
            missing_tables=("item_text",),
        )
        identifiers = allocate_identifiers(client, "wotlkcharacters", 189, item_rows("11"))
        self.assertEqual(identifiers.item_texts, {})
        self.assertNotIn("FROM item_text", client.queries[0])

    def test_source_ids_are_allocated_in_ascending_order(self):
        client = FakeClient({"characters": "0", "item_instance": "0", "item_text": "0", "character_pet": "0"})
        self.assertEqual(allocate_identifiers(client, "classiccharacters", 189, item_rows("12", "11")).items, {11: 1, 12: 2})


class ApplyIdentifiersTest(unittest.TestCase):
    def setUp(self):
        self.identifiers = make_identifiers()

    def test_the_character_row_gets_the_new_guid(self):
        row = RowToWrite("characters", {"guid": "189", "name": "Roshkosh"})
        self.assertEqual(apply_identifiers(row, self.identifiers).columns, {"guid": "501", "name": "Roshkosh"})

    def test_an_item_row_gets_its_guid_owner_and_text(self):
        row = RowToWrite("item_instance", {"guid": "11", "owner_guid": "189", "itemTextId": "31", "itemEntry": "6948"})
        self.assertEqual(
            apply_identifiers(row, self.identifiers).columns,
            {"guid": "901", "owner_guid": "501", "itemTextId": "41", "itemEntry": "6948"},
        )

    def test_an_item_without_text_keeps_zero(self):
        row = RowToWrite("item_instance", {"guid": "12", "owner_guid": "189", "itemTextId": "0"})
        self.assertEqual(apply_identifiers(row, self.identifiers).columns["itemTextId"], "0")

    def test_an_inventory_row_maps_its_item_and_bag(self):
        row = RowToWrite("character_inventory", {"guid": "189", "bag": "11", "item": "12", "item_template": "6948"})
        self.assertEqual(
            apply_identifiers(row, self.identifiers).columns,
            {"guid": "501", "bag": "901", "item": "902", "item_template": "6948"},
        )

    def test_pet_tables_use_the_pet_identifier(self):
        pet_row = RowToWrite("character_pet", {"id": "5", "owner": "189", "entry": "100"})
        aura_row = RowToWrite("pet_aura", {"guid": "5", "spell": "10"})
        self.assertEqual(apply_identifiers(pet_row, self.identifiers).columns, {"id": "8", "owner": "501", "entry": "100"})
        self.assertEqual(apply_identifiers(aura_row, self.identifiers).columns, {"guid": "8", "spell": "10"})

    def test_an_aura_caster_outside_the_copy_keeps_its_guid(self):
        own_aura = RowToWrite("character_aura", {"guid": "189", "caster_guid": "189", "item_guid": "11"})
        other_aura = RowToWrite("character_aura", {"guid": "189", "caster_guid": "1737939173376", "item_guid": "0"})
        self.assertEqual(apply_identifiers(own_aura, self.identifiers).columns["caster_guid"], "501")
        self.assertEqual(apply_identifiers(own_aura, self.identifiers).columns["item_guid"], "901")
        self.assertEqual(apply_identifiers(other_aura, self.identifiers).columns["caster_guid"], "1737939173376")
        self.assertEqual(apply_identifiers(other_aura, self.identifiers).columns["item_guid"], "0")

    def test_the_hearth_row_gets_the_new_character_guid(self):
        row = RowToWrite("character_homebind", {"guid": "189", "map": "0", "zone": "1"})
        self.assertEqual(
            apply_identifiers(row, self.identifiers).columns,
            {"guid": "501", "map": "0", "zone": "1"},
        )

    def test_an_unknown_identifier_is_a_validation_error(self):
        row = RowToWrite("character_inventory", {"guid": "189", "bag": "0", "item": "999"})
        with self.assertRaises(ValidationError):
            apply_identifiers(row, self.identifiers)
