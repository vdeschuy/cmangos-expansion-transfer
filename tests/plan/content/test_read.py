"""Tests for content read."""

import unittest

from tests.plan.content.support import *  # noqa: F401,F403

class WorldReferencesClient:
    def __init__(self, rows_by_table):
        self.rows_by_table = rows_by_table
        self.queries = []

    def query(self, database, sql):
        self.queries.append(sql)
        for table_name, rows in self.rows_by_table.items():
            if f"FROM {table_name}" in sql:
                return rows
        return []


class ReadDbcReferencesTest(unittest.TestCase):
    def test_reads_ids_and_names_for_each_expansion(self):
        for expansion in Expansion:
            with self.subTest(expansion=expansion), tempfile.TemporaryDirectory() as directory:
                dbc_directory = Path(directory) / expansion
                write_reference_set(dbc_directory, expansion)
                catalog = read_dbc_catalog(dbc_directory, expansion)
                for category, (record_id, name) in SAMPLE_RECORDS.items():
                    dbc_file_path = dbc_directory / DBC_FILES_BY_CATEGORY[category]
                    if not dbc_file_path.is_file():
                        continue
                    with self.subTest(expansion=expansion, category=category):
                        content_category = catalog.categories[category]
                        self.assertIn(record_id, content_category.record_ids)
                        self.assertEqual(content_category.names_by_id[record_id], name)

    def test_classic_has_no_titles(self):
        with tempfile.TemporaryDirectory() as directory:
            dbc_directory = Path(directory) / Expansion.CLASSIC
            write_reference_set(dbc_directory, Expansion.CLASSIC)
            catalog = read_dbc_catalog(dbc_directory, Expansion.CLASSIC)
        self.assertEqual(catalog.categories["title"].record_ids, frozenset())
        self.assertEqual(catalog.categories["title"].names_by_id, {})

    def test_enchant_has_ids_but_no_names(self):
        with tempfile.TemporaryDirectory() as directory:
            dbc_directory = Path(directory) / Expansion.TBC
            write_reference_set(dbc_directory, Expansion.TBC)
            catalog = read_dbc_catalog(dbc_directory, Expansion.TBC)
        self.assertIn("enchant", catalog.categories)
        self.assertEqual(catalog.categories["enchant"].names_by_id, {})


class ReadWorldReferencesTest(unittest.TestCase):
    def test_reads_only_the_referenced_ids(self):
        client = WorldReferencesClient({"item_template": [["6948", "Hearthstone"]]})
        index = read_world_catalog(client, "classicmangos", {"item": frozenset({6948})}, {})
        self.assertEqual(index.categories["item"].record_ids, frozenset({6948}))
        self.assertEqual(index.categories["item"].names_by_id, {6948: "Hearthstone"})
        self.assertEqual(len(client.queries), 1)
        self.assertIn("entry IN (6948)", client.queries[0])

    def test_a_source_name_widens_the_query(self):
        client = WorldReferencesClient({"item_template": [["3030", "Light Shot"]]})
        index = read_world_catalog(client, "classicmangos", {"item": frozenset({3030})}, {"item": {3030: "Light Shot"}})
        self.assertIn("entry IN (3030)", client.queries[0])
        self.assertIn("name IN (CONVERT(X'", client.queries[0])
        self.assertEqual(index.categories["item"].names_by_id, {3030: "Light Shot"})

    def test_categories_without_references_are_not_queried(self):
        client = WorldReferencesClient({})
        index = read_world_catalog(client, "classicmangos", {}, {})
        self.assertEqual(client.queries, [])
        self.assertEqual(index.categories, {})
