"""Tests for applying a reviewed plan."""

import contextlib
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cmangos_expansion_transfer.apply.copy as apply_module
from cmangos_expansion_transfer.apply.probe_realm import RealmSummary
from cmangos_expansion_transfer.config import Config
from cmangos_expansion_transfer.db import sql_text_literal
from cmangos_expansion_transfer.errors import ConfigError, ValidationError
from cmangos_expansion_transfer.expansion import Expansion
from cmangos_expansion_transfer.plan import CharacterPlan, TargetAccount
from cmangos_expansion_transfer.plan.character import CharacterSummary
from cmangos_expansion_transfer.plan.decisions import PlanDecisions, RowDecision
from cmangos_expansion_transfer.plan.decisions import Outcome
from cmangos_expansion_transfer.plan.report import render_report
from tests.test_db import make_stack

SUMMARY = CharacterSummary(guid=189, name="Roshkosh", account=26, level=60, race=7, class_id=4, online=False)
ACCOUNT = TargetAccount(account_id=25, username="ADMIN")
PLAN_DECISIONS = PlanDecisions(
    decisions=(
        RowDecision("characters", Outcome.KEPT, target_values={"guid": "189", "name": "Roshkosh"}),
        RowDecision("character_homebind", Outcome.KEPT, target_values={"guid": "189", "map": "0", "zone": "1"}),
        RowDecision("character_pet", Outcome.KEPT, target_values={"id": "5", "owner": "189", "entry": "100"}),
        RowDecision("item_instance", Outcome.KEPT, target_values={"guid": "11", "owner_guid": "189", "itemTextId": "31", "itemEntry": "6948"}),
        RowDecision("item_text", Outcome.KEPT, target_values={"id": "31", "text": "Gift"}),
    ),
    tables=("characters", "character_homebind", "character_pet", "item_instance", "item_text"),
)


def make_config(*, source_expansion: Expansion, target_expansion: Expansion) -> Config:
    return Config(
        source=make_stack(
            expansion=source_expansion,
            characters_db=f"{source_expansion.value}characters",
            world_db=f"{source_expansion.value}mangos",
            realmd_db=f"{source_expansion.value}realmd",
        ),
        target=make_stack(
            expansion=target_expansion,
            characters_db=f"{target_expansion.value}characters",
            world_db=f"{target_expansion.value}mangos",
            realmd_db=f"{target_expansion.value}realmd",
        ),
    )


def make_plan(*, source_expansion: Expansion, target_expansion: Expansion) -> CharacterPlan:
    return CharacterPlan(
        character=SUMMARY,
        source_expansion=source_expansion,
        target_expansion=target_expansion,
        account=ACCOUNT,
        decisions=PLAN_DECISIONS,
    )


class FakeTarget:
    def __init__(self):
        self.scripts = []
        self.script_databases = []
        self.queries = []
        self.maximums = {"characters": "500", "item_instance": "900", "item_text": "40", "character_pet": "7"}

    def execute_script(self, database, script):
        self.script_databases.append(database)
        self.scripts.append(script)

    def query(self, database, sql):
        self.queries.append(sql)
        if "SELECT (SELECT" in sql:
            return [[self.maximums["characters"], self.maximums["item_instance"], self.maximums["item_text"], self.maximums["character_pet"]]]
        return [["501"]]


class ApplyTest(unittest.TestCase):
    source_expansion: Expansion = Expansion.TBC
    target_expansion: Expansion = Expansion.CLASSIC

    def setUp(self):
        self.config = make_config(source_expansion=self.source_expansion, target_expansion=self.target_expansion)
        self.plan = make_plan(source_expansion=self.source_expansion, target_expansion=self.target_expansion)
        self.target = FakeTarget()
        self.source = mock.MagicMock()
        self.dump_calls = []
        patchers = [
            mock.patch.object(apply_module, "open_stack_clients", return_value=contextlib.nullcontext((self.source, self.target))),
            mock.patch.object(apply_module, "build_plan", return_value=self.plan),
            mock.patch.object(apply_module, "read_realms", return_value=(RealmSummary(1, "MaNGOS", "127.0.0.1", 8087),)),
            mock.patch.object(apply_module, "require_realms_stopped"),
            mock.patch.object(apply_module, "find_dump_client", return_value="/usr/bin/mariadb-dump"),
            mock.patch.object(apply_module, "write_characters_dump", side_effect=lambda *args: self.dump_calls.append(args)),
            mock.patch.object(
                apply_module,
                "read_table_engines",
                return_value={
                    "characters": "InnoDB",
                    "character_homebind": "InnoDB",
                    "character_pet": "InnoDB",
                    "item_instance": "InnoDB",
                    "item_text": "InnoDB",
                },
            ),
        ]
        for patcher in patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_apply(self, *, report_bytes=None, backup_exists=False):
        with tempfile.TemporaryDirectory() as directory:
            report_path = Path(directory) / "plan.md"
            report_path.write_bytes(render_report(self.plan).encode("utf-8") if report_bytes is None else report_bytes)
            backup_path = Path(directory) / "backup.sql"
            if backup_exists:
                backup_path.write_text("old dump", encoding="utf-8")
            summary = apply_module.apply(self.config, "Roshkosh", "admin", report_path, backup_path)
            return summary, report_path.read_bytes(), backup_path

    def test_a_reviewed_plan_is_written_in_one_transaction(self):
        summary, reviewed_bytes, backup_path = self.run_apply()
        self.assertEqual(summary.target_guid, 501)
        self.assertEqual(summary.rows_written, 5)
        self.assertEqual(summary.tables_written, 5)
        self.assertEqual(summary.account_name, "ADMIN")
        self.assertEqual(summary.backup_path, backup_path)
        self.assertEqual(len(self.dump_calls), 1)
        self.assertIs(self.dump_calls[0][0], self.target)
        self.assertEqual(self.target.script_databases, [self.config.target.characters_db])
        self.assertNotEqual(self.config.target.characters_db, self.config.source.characters_db)
        script = self.target.scripts[0]
        self.assertTrue(script.startswith("START TRANSACTION;\n"))
        self.assertTrue(script.endswith("\nCOMMIT;\n"))
        for identifier in ("501", "8", "901", "41"):
            self.assertIn(sql_text_literal(identifier), script)
        for source_identifier in ("189", "5", "11", "31"):
            self.assertNotIn(sql_text_literal(source_identifier), script)
        self.assertLess(script.index("INSERT INTO `characters`"), script.index("INSERT INTO `character_pet`"))
        homebind_insert = next(statement for statement in script.splitlines() if "INSERT INTO `character_homebind`" in statement)
        self.assertIn(sql_text_literal("501"), homebind_insert)
        self.assertEqual(reviewed_bytes, render_report(self.plan).encode("utf-8"))

    def test_the_plan_is_rebuilt_from_the_configured_stacks(self):
        self.run_apply()
        apply_module.build_plan.assert_called_once_with(
            config=self.config,
            character_name="Roshkosh",
            account_name="admin",
            source_client=self.source,
            target_client=self.target,
        )

    def test_a_changed_report_writes_nothing(self):
        with self.assertRaises(ValidationError):
            self.run_apply(report_bytes=render_report(self.plan).encode("utf-8") + b" ")
        self.assertEqual(self.target.scripts, [])
        self.assertEqual(self.dump_calls, [])

    def test_a_report_from_the_other_direction_writes_nothing(self):
        other_plan = make_plan(source_expansion=self.target_expansion, target_expansion=self.source_expansion)
        with self.assertRaises(ValidationError):
            self.run_apply(report_bytes=render_report(other_plan).encode("utf-8"))
        self.assertEqual(self.target.scripts, [])
        self.assertEqual(self.dump_calls, [])

    def test_a_non_transactional_table_is_refused_before_the_dump(self):
        with mock.patch.object(apply_module, "read_table_engines", return_value={"characters": "MyISAM"}):
            with self.assertRaises(ValidationError):
                self.run_apply()
        self.assertEqual(self.dump_calls, [])
        self.assertEqual(self.target.scripts, [])

    def test_a_running_realm_writes_nothing(self):
        with mock.patch.object(apply_module, "require_realms_stopped", side_effect=ValidationError("MaNGOS: the realm answers on 127.0.0.1:8087")):
            with self.assertRaises(ValidationError):
                self.run_apply()
        self.assertEqual(self.target.scripts, [])
        self.assertEqual(self.dump_calls, [])

    def test_an_existing_backup_is_refused_before_a_client_is_opened(self):
        open_stack_clients = apply_module.open_stack_clients
        with self.assertRaises(ConfigError):
            self.run_apply(backup_exists=True)
        open_stack_clients.assert_not_called()
        self.assertEqual(self.target.scripts, [])


class ClassicToTbcApplyTest(ApplyTest):
    source_expansion: Expansion = Expansion.CLASSIC
    target_expansion: Expansion = Expansion.TBC


class TbcToWotlkApplyTest(ApplyTest):
    source_expansion: Expansion = Expansion.TBC
    target_expansion: Expansion = Expansion.WOTLK


class WotlkToTbcApplyTest(ApplyTest):
    source_expansion: Expansion = Expansion.WOTLK
    target_expansion: Expansion = Expansion.TBC
