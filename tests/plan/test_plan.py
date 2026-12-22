"""Tests for the plan command's eligibility checks."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cmangos_expansion_transfer.plan.build as plan_module

from cmangos_expansion_transfer.config import Config
from cmangos_expansion_transfer.expansion import Expansion
from cmangos_expansion_transfer.plan.character import PLANNED_TABLES, CharacterSummary, SourceCharacter
from cmangos_expansion_transfer.plan.content import ContentCatalog
from cmangos_expansion_transfer.plan.decisions import PlanDecisions, RowDecision
from cmangos_expansion_transfer.plan.decisions import Outcome
from cmangos_expansion_transfer.errors import ConfigError, ValidationError
from cmangos_expansion_transfer.plan import (
    CharacterPlan,
    DroppedTable,
    tables_missing_from_target,
    ExistingTargetCharacter,
    PlanSummary,
    TargetAccount,
    find_target_character,
    titles_if_missing,
    require_eligible_character,
    require_free_report_path,
    require_free_target_name,
    require_target_account,
    summarise_character_plan,
    write_report_file,
)
from cmangos_expansion_transfer.plan.decisions import Outcome
from cmangos_expansion_transfer.plan.directions import direction_for
from cmangos_expansion_transfer.plan.start_location import StartLocation, read_start_location
from tests.test_db import make_stack

TARGET_RACES = frozenset({1, 2, 3, 4, 5, 6, 7, 8, 9})
TARGET_CLASSES = frozenset({1, 2, 3, 4, 5, 7, 8, 9, 11})


class FakeClient:
    def __init__(self, rows):
        self.rows = rows
        self.database = None
        self.sql = None

    def query(self, database, sql):
        self.database = database
        self.sql = sql
        return self.rows


def make_character(**overrides) -> CharacterSummary:
    values = {"guid": 189, "name": "Roshkosh", "account": 26, "level": 60, "race": 7, "class_id": 4, "online": False}
    values.update(overrides)
    return CharacterSummary(**values)


class RequireEligibleCharacterTest(unittest.TestCase):
    def test_level_sixty_gnome_rogue_offline_passes(self):
        require_eligible_character(make_character(), Expansion.CLASSIC, TARGET_RACES, TARGET_CLASSES)

    def test_level_above_the_target_cap_names_the_level(self):
        with self.assertRaises(ValidationError) as caught:
            require_eligible_character(make_character(level=61), Expansion.CLASSIC, TARGET_RACES, TARGET_CLASSES)
        message = str(caught.exception)
        self.assertIn("level 61", message)
        self.assertIn("classic cap of 60", message)

    def test_a_seventy_character_fits_a_tbc_target(self):
        require_eligible_character(make_character(level=70), Expansion.TBC, TARGET_RACES, TARGET_CLASSES)

    def test_a_seventy_one_character_fails_a_tbc_target(self):
        with self.assertRaises(ValidationError) as caught:
            require_eligible_character(make_character(level=71), Expansion.TBC, TARGET_RACES, TARGET_CLASSES)
        self.assertIn("tbc cap of 70", str(caught.exception))

    def test_race_absent_from_the_target_names_it(self):
        with self.assertRaises(ValidationError) as caught:
            require_eligible_character(make_character(race=10), Expansion.CLASSIC, TARGET_RACES, TARGET_CLASSES)
        self.assertIn("race 10", str(caught.exception))

    def test_class_absent_from_the_target_names_it(self):
        with self.assertRaises(ValidationError) as caught:
            require_eligible_character(make_character(class_id=6), Expansion.CLASSIC, TARGET_RACES, TARGET_CLASSES)
        self.assertIn("class 6", str(caught.exception))

    def test_online_character_is_refused(self):
        with self.assertRaises(ValidationError) as caught:
            require_eligible_character(make_character(online=True), Expansion.CLASSIC, TARGET_RACES, TARGET_CLASSES)
        self.assertIn("online", str(caught.exception))

    def test_level_is_reported_before_online(self):
        with self.assertRaises(ValidationError) as caught:
            require_eligible_character(make_character(level=61, online=True), Expansion.CLASSIC, TARGET_RACES, TARGET_CLASSES)
        self.assertIn("level 61", str(caught.exception))


class TargetAccountTest(unittest.TestCase):
    def test_returns_the_stored_username(self):
        client = FakeClient([["26", "ADMIN"]])
        account = require_target_account(client, "classicrealmd", "admin")
        self.assertEqual(account, TargetAccount(account_id=26, username="ADMIN"))
        self.assertEqual(client.database, "classicrealmd")
        self.assertIn("CONVERT(X'", client.sql)

    def test_missing_account_is_named(self):
        with self.assertRaises(ValidationError) as caught:
            require_target_account(FakeClient([]), "classicrealmd", "nobody")
        self.assertIn("'nobody'", str(caught.exception))


class TargetNameTest(unittest.TestCase):
    def test_returns_none_when_free(self):
        self.assertIsNone(find_target_character(FakeClient([]), "classiccharacters", "Roshkosh"))

    def test_returns_the_existing_character(self):
        existing = find_target_character(FakeClient([["77", "Roshkosh"]]), "classiccharacters", "Roshkosh")
        self.assertEqual(existing, ExistingTargetCharacter(guid=77, name="Roshkosh"))

    def test_a_taken_name_is_refused_with_its_guid(self):
        existing = ExistingTargetCharacter(guid=77, name="Roshkosh")
        with self.assertRaises(ValidationError) as caught:
            require_free_target_name("Roshkosh", existing)
        self.assertEqual(str(caught.exception), "'Roshkosh' already exists on the target as GUID 77")

    def test_a_free_name_is_allowed(self):
        require_free_target_name("Roshkosh", None)


def make_character_plan(decisions=(), tables=("character_spell",)) -> CharacterPlan:
    return CharacterPlan(
        character=make_character(),
        source_expansion=Expansion.TBC,
        target_expansion=Expansion.CLASSIC,
        account=TargetAccount(account_id=3, username="admin"),
        decisions=PlanDecisions(decisions=tuple(decisions), tables=tuple(tables)),
    )


class ReportPathTest(unittest.TestCase):
    def test_a_free_path_is_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            require_free_report_path(Path(directory) / "plan.md")

    def test_an_existing_report_is_refused_and_named(self):
        with tempfile.TemporaryDirectory() as directory:
            report_path = Path(directory) / "plan.md"
            report_path.write_text("reviewed", encoding="utf-8")
            with self.assertRaises(ConfigError) as caught:
                require_free_report_path(report_path)
        self.assertIn("plan.md", str(caught.exception))
        self.assertIn("refusing to overwrite", str(caught.exception))

    def test_the_report_is_written_as_utf8_lf_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            report_path = Path(directory) / "plan.md"
            report_text = "# Character copy plan\n\n- Character: Épée\n"
            write_report_file(report_path, report_text)
            written_bytes = report_path.read_bytes()
            self.assertEqual(written_bytes, report_text.encode("utf-8"))
            self.assertNotIn(b"\r", written_bytes)

    def test_writing_never_overwrites_an_existing_report(self):
        with tempfile.TemporaryDirectory() as directory:
            report_path = Path(directory) / "plan.md"
            report_path.write_text("reviewed", encoding="utf-8")
            with self.assertRaises(ConfigError):
                write_report_file(report_path, "new")
            self.assertEqual(report_path.read_text(encoding="utf-8"), "reviewed")


class SummariseCharacterPlanTest(unittest.TestCase):
    def test_it_counts_kept_rows_and_each_itemised_decision(self):
        from cmangos_expansion_transfer.plan.decisions import FieldChange

        decisions = (
            RowDecision("character_spell", Outcome.KEPT, target_values={"spell": "10"}),
            RowDecision("character_spell", Outcome.KEPT, target_values={"spell": "11"}),
            RowDecision("character_spell", Outcome.MAPPED, source_id=20, target_id=21, target_values={"spell": "21"}),
            RowDecision("item_instance", Outcome.DROPPED, source_id=999),
            RowDecision("characters", Outcome.KEPT, target_values={"guid": "189"}, field_changes=(
                FieldChange(("watchedFaction",), "hearth reset"),
            )),
        )
        summary = summarise_character_plan(make_character_plan(decisions=decisions), Path("plan.md"))
        self.assertEqual(
            summary,
            PlanSummary(
                character_name="Roshkosh",
                source_guid=189,
                account_name="admin",
                report_path=Path("plan.md"),
                kept=3,
                mapped=1,
                dropped=1,
                reset=1,
            ),
        )


class TitlesTest(unittest.TestCase):
    def test_a_target_with_title_columns_adds_nothing(self):
        self.assertEqual(titles_if_missing(("guid", "chosenTitle", "knownTitles")), ())

    def test_a_target_without_title_columns_reports_titles(self):
        titles = titles_if_missing(("guid", "watchedFaction", "ammoId"))
        self.assertEqual(len(titles), 1)
        self.assertEqual(titles[0].label, "Titles")
        self.assertIn("knownTitles", titles[0].note)


class ReadStartLocationTest(unittest.TestCase):
    def test_the_playercreateinfo_row_becomes_a_start_location(self):
        client = FakeClient([["0", "1", "-6240.32", "331.033", "382.758", "0"]])
        location = read_start_location(client, "classicmangos", 7, 4)
        self.assertEqual(location, StartLocation("0", "1", "-6240.32", "331.033", "382.758", "0"))
        self.assertEqual(client.database, "classicmangos")
        self.assertIn("playercreateinfo", client.sql)
        self.assertIn("race = 7", client.sql)

    def test_a_missing_row_names_the_race_and_class(self):
        with self.assertRaises(ValidationError) as caught:
            read_start_location(FakeClient([]), "classicmangos", 7, 4)
        self.assertIn("race 7", str(caught.exception))
        self.assertIn("class 4", str(caught.exception))


class TablesMissingFromTargetTest(unittest.TestCase):
    def test_a_table_the_target_lacks_is_dropped(self):
        source_tables = ("characters", "character_declinedname", "character_pet")
        target_tables = frozenset({"characters", "character_pet"})
        self.assertEqual(
            tables_missing_from_target(source_tables, target_tables),
            (DroppedTable("character_declinedname", "the target characters database has no such table"),),
        )

    def test_every_present_table_is_kept_out_of_the_list(self):
        table_names = ("characters", "character_pet")
        self.assertEqual(tables_missing_from_target(table_names, frozenset(table_names)), ())


class BuildCharacterPlanTest(unittest.TestCase):
    def build_character_plan(
        self,
        config=None,
        target_columns=("guid", "account", "name"),
        target_tables=frozenset({"characters"}),
        target_columns_by_table=None,
    ):
        summary = CharacterSummary(guid=189, name="Roshkosh", account=26, level=60, race=7, class_id=4, online=False)
        decisions = PlanDecisions(
            decisions=(RowDecision("characters", Outcome.KEPT, target_values={"guid": "189"}),),
            tables=("characters",),
        )
        start_location = StartLocation(map_id="0", zone_id="1", position_x="-6240.32", position_y="331.033", position_z="382.758", orientation="0")
        source_client = mock.MagicMock()
        target_client = mock.MagicMock()
        config = config or Config(source=make_stack(), target=make_stack(characters_db="classiccharacters", expansion=Expansion.CLASSIC))
        if target_columns_by_table is None:
            target_columns_by_table = {"characters": target_columns}
        with mock.patch.multiple(
            plan_module,
            require_valid_config=mock.DEFAULT,
            validate_stacks=mock.DEFAULT,
            read_character_summary=mock.DEFAULT,
            _allowed_race_and_class_ids=mock.DEFAULT,
            read_source_character=mock.DEFAULT,
            used_world_ids_by_category=mock.DEFAULT,
            read_world_catalog=mock.DEFAULT,
            require_target_account=mock.DEFAULT,
            find_target_character=mock.DEFAULT,
            read_column_names_by_table=mock.DEFAULT,
            read_existing_tables=mock.DEFAULT,
            read_start_location=mock.DEFAULT,
            read_talent_spell_ids=mock.DEFAULT,
            decide_character=mock.DEFAULT,
        ) as patched:
            patched["read_character_summary"].return_value = summary
            patched["_allowed_race_and_class_ids"].return_value = (frozenset({7}), frozenset({4}))
            patched["read_source_character"].return_value = SourceCharacter.from_tables(summary, {}, {})
            patched["used_world_ids_by_category"].return_value = {}
            patched["read_world_catalog"].return_value = ContentCatalog(categories={})
            patched["require_target_account"].return_value = TargetAccount(account_id=25, username="ADMIN")
            patched["find_target_character"].return_value = None
            patched["read_column_names_by_table"].return_value = target_columns_by_table
            patched["read_existing_tables"].return_value = target_tables
            patched["read_start_location"].return_value = start_location
            patched["read_talent_spell_ids"].return_value = frozenset({13750})
            patched["decide_character"].return_value = decisions
            character_plan = plan_module.build_plan(config, "Roshkosh", "admin", source_client, target_client)
        return character_plan, patched

    def test_the_target_schema_and_the_classified_rows_reach_the_plan(self):
        character_plan, patched = self.build_character_plan()
        self.assertEqual(character_plan.decisions, patched["decide_character"].return_value)
        call_kwargs = patched["decide_character"].call_args.kwargs
        self.assertEqual(call_kwargs["target_tables"], frozenset({"characters"}))
        self.assertEqual(call_kwargs["talent_spells"], frozenset({13750}))
        self.assertEqual(call_kwargs["target_columns_by_table"], {"characters": ("guid", "account", "name")})
        self.assertEqual(call_kwargs["target"].columns, ("guid", "account", "name"))

    def test_a_classic_plan_carries_the_classic_direction(self):
        config = Config(
            source=make_stack(expansion=Expansion.CLASSIC, characters_db="classiccharacters", world_db="classicmangos", realmd_db="classicrealmd"),
            target=make_stack(),
        )
        character_plan, _ = self.build_character_plan(
            config,
            target_columns=("guid", "account", "name", "chosenTitle", "knownTitles"),
            target_tables=frozenset(PLANNED_TABLES),
        )
        direction = direction_for(Expansion.CLASSIC, Expansion.TBC)
        self.assertEqual((character_plan.source_expansion, character_plan.target_expansion), (Expansion.CLASSIC, Expansion.TBC))
        self.assertEqual(character_plan.dropped_tables, direction.dropped_tables)
        self.assertEqual(character_plan.not_transferred, direction.not_transferred)

    def test_a_tbc_to_wotlk_plan_drops_item_text_and_passes_target_columns(self):
        config = Config(
            source=make_stack(),
            target=make_stack(expansion=Expansion.WOTLK, characters_db="wotlkcharacters", world_db="wotlkmangos", realmd_db="wotlkrealmd"),
        )
        target_columns_by_table = {
            "characters": ("guid", "account", "name", "chosenTitle", "knownTitles"),
            "item_instance": ("guid", "owner_guid", "itemEntry"),
        }
        target_tables = frozenset(PLANNED_TABLES) - {"item_text"}
        character_plan, patched = self.build_character_plan(
            config,
            target_columns_by_table=target_columns_by_table,
            target_tables=target_tables,
        )
        call_kwargs = patched["decide_character"].call_args.kwargs
        self.assertEqual(call_kwargs["target_tables"], target_tables)
        self.assertEqual(call_kwargs["target_columns_by_table"], target_columns_by_table)
        self.assertEqual(patched["read_column_names_by_table"].call_args.args[1:], ("wotlkcharacters", PLANNED_TABLES))
        direction = direction_for(Expansion.TBC, Expansion.WOTLK)
        self.assertEqual(
            character_plan.dropped_tables,
            direction.dropped_tables + (DroppedTable("item_text", "the target characters database has no such table"),),
        )
        self.assertEqual(character_plan.not_transferred, direction.not_transferred)

    def test_a_wotlk_to_tbc_plan_carries_the_wotlk_direction(self):
        config = Config(
            source=make_stack(expansion=Expansion.WOTLK, characters_db="wotlkcharacters", world_db="wotlkmangos", realmd_db="wotlkrealmd"),
            target=make_stack(),
        )
        target_columns_by_table = {
            "characters": ("guid", "account", "name", "chosenTitle", "knownTitles"),
            "character_action": ("guid", "button", "action", "type"),
        }
        character_plan, patched = self.build_character_plan(
            config,
            target_columns_by_table=target_columns_by_table,
            target_tables=frozenset(PLANNED_TABLES),
        )
        direction = direction_for(Expansion.WOTLK, Expansion.TBC)
        self.assertEqual((character_plan.source_expansion, character_plan.target_expansion), (Expansion.WOTLK, Expansion.TBC))
        self.assertEqual(character_plan.dropped_tables, direction.dropped_tables)
        self.assertEqual(character_plan.not_transferred, direction.not_transferred)
        self.assertEqual(patched["decide_character"].call_args.kwargs["target_columns_by_table"], target_columns_by_table)
