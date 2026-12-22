"""Tests for unchanged."""

import unittest

from tests.plan.decisions.support import *  # noqa: F401,F403

class UnchangedTablesTest(unittest.TestCase):
    def test_every_row_of_a_kept_table_is_counted(self):
        source = make_source({
            "character_declinedname": ({"guid": "189"},),
            "character_account_data": ({"guid": "189", "type": "5"}, {"guid": "189", "type": "3"}),
        })
        decisions = keep_unchanged_tables(source)
        self.assertEqual(decisions.kept_by_table, {"character_account_data": 2, "character_declinedname": 1})
        self.assertEqual(
            decisions.written_rows,
            (
                RowToWrite("character_account_data", {"guid": "189", "type": "5"}),
                RowToWrite("character_account_data", {"guid": "189", "type": "3"}),
                RowToWrite("character_declinedname", {"guid": "189"}),
            ),
        )

    def test_absent_tables_count_zero(self):
        decisions = keep_unchanged_tables(make_source({}))
        self.assertEqual(decisions.kept_by_table, {"character_account_data": 0, "character_declinedname": 0})
        self.assertEqual(decisions.written_rows, ())
