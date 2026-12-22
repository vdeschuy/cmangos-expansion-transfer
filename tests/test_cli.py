"""Tests for the command-line interface."""

import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from importlib.metadata import version

from cmangos_expansion_transfer.apply import ApplySummary
from cmangos_expansion_transfer.cli import main
from cmangos_expansion_transfer.errors import ConfigError, ValidationError
from cmangos_expansion_transfer.expansion import Expansion
from cmangos_expansion_transfer.plan import PlanSummary
from cmangos_expansion_transfer.validate import StackReport, ValidationReport
from tests.test_config import toml_stack


def make_report() -> ValidationReport:
    source = StackReport(Expansion.TBC, "TBC-DB v1.11", "required_s2493", "required_s2500", "ACID 2.4.3")
    target = StackReport(Expansion.CLASSIC, "Classic DB v1.12", "required_s2490", "required_s2501", "")
    return ValidationReport(source=source, target=target)


class VersionOptionTest(unittest.TestCase):
    def test_version_prints_the_installed_version_and_exits_0(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            with self.assertRaises(SystemExit) as caught:
                main(["--version"])
        self.assertEqual(caught.exception.code, 0)
        installed = version("cmangos-expansion-transfer")
        self.assertEqual(output.getvalue().strip(), f"cmangos-expansion-transfer {installed}")

    def test_version_does_not_need_a_command_or_a_config(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            with self.assertRaises(SystemExit):
                main(["--version"])
        self.assertNotIn("error:", output.getvalue())


class ValidateCommandTest(unittest.TestCase):
    @mock.patch("cmangos_expansion_transfer.cli.validate", return_value=make_report())
    def test_valid_config_prints_both_stacks(self, mock_validate):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            path.write_text(toml_stack("source", "tbc") + toml_stack("target", "classic"), encoding="utf-8",)
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = main(["validate", "--config", str(path)])
        self.assertEqual(code, 0)
        text = output.getvalue()
        self.assertIn("source: tbc\n  world version: TBC-DB v1.11", text)
        self.assertIn("  creature AI: ACID 2.4.3", text)
        self.assertIn("  characters revision: required_s2493", text)
        self.assertIn("  realmd revision: required_s2500", text)
        self.assertIn("target: classic\n  world version: Classic DB v1.12", text)
        self.assertIn("  creature AI: not installed", text)
        self.assertIn("Validation OK!", text)
        self.assertEqual(mock_validate.call_count, 1)

    def test_missing_config_argument_exits_2(self):
        error = io.StringIO()
        with contextlib.redirect_stderr(error):
            with self.assertRaises(SystemExit) as caught:
                main(["validate"])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("--config", error.getvalue())

    def test_config_error_prints_to_stderr_and_exits_2(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            text = toml_stack("source", "tbc") + toml_stack("target", "classic")
            text = text.replace('host = "127.0.0.1"', "host = 123", 1)
            path.write_text(text, encoding="utf-8")
            output = io.StringIO()
            error = io.StringIO()
            with contextlib.redirect_stdout(output):
                with contextlib.redirect_stderr(error):
                    code = main(["validate", "--config", str(path)])
        self.assertEqual(code, 2)
        self.assertEqual(output.getvalue(), "")
        self.assertIn("source.host must be a string", error.getvalue())

    @mock.patch("cmangos_expansion_transfer.cli.validate", side_effect=ValidationError("tbc.world: expected a version starting with 'TBC-DB', found 'WoTLKDB v1.9'"))
    def test_validation_error_prints_to_stderr_and_exits_3(self, mock_validate):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            path.write_text(toml_stack("source", "tbc") + toml_stack("target", "classic"), encoding="utf-8",)
            output = io.StringIO()
            error = io.StringIO()
            with contextlib.redirect_stdout(output):
                with contextlib.redirect_stderr(error):
                    code = main(["validate", "--config", str(path)])
        self.assertEqual(code, 3)
        self.assertEqual(output.getvalue(), "")
        self.assertIn("tbc.world", error.getvalue())


def make_plan_summary() -> PlanSummary:
    return PlanSummary(
        character_name="Roshkosh",
        source_guid=189,
        account_name="ADMIN",
        report_path=Path("plan.md"),
        kept=1004,
        mapped=0,
        dropped=41,
        reset=12,
    )


class PlanCommandTest(unittest.TestCase):
    @mock.patch("cmangos_expansion_transfer.cli.plan", return_value=make_plan_summary())
    def test_a_plan_prints_the_character_account_report_and_counts(self, mock_plan):
        with tempfile.TemporaryDirectory() as directory:
            config_path = Path(directory) / "config.toml"
            config_path.write_text(toml_stack("source", "tbc") + toml_stack("target", "classic"), encoding="utf-8")
            report_path = Path(directory) / "plan.md"
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = main(["plan", "--config", str(config_path), "--character", "Roshkosh", "--account", "admin", "--report", str(report_path)])
        self.assertEqual(code, 0)
        text = output.getvalue()
        self.assertIn("plan: Roshkosh (source GUID 189), target account `ADMIN`", text)
        self.assertIn("  report: plan.md", text)
        self.assertIn("  kept: 1004", text)
        self.assertIn("  mapped: 0", text)
        self.assertIn("  dropped: 41", text)
        self.assertIn("  reset: 12", text)
        plan_arguments = mock_plan.call_args
        self.assertEqual(plan_arguments.args[1:], ("Roshkosh", "admin", report_path))
        self.assertEqual(plan_arguments.kwargs, {})

    @mock.patch("cmangos_expansion_transfer.cli.plan", side_effect=ConfigError("plan.md: report file already exists; refusing to overwrite it"))
    def test_an_existing_report_exits_2_and_names_the_file(self, mock_plan):
        with tempfile.TemporaryDirectory() as directory:
            config_path = Path(directory) / "config.toml"
            config_path.write_text(toml_stack("source", "tbc") + toml_stack("target", "classic"), encoding="utf-8")
            output = io.StringIO()
            error = io.StringIO()
            with contextlib.redirect_stdout(output):
                with contextlib.redirect_stderr(error):
                    code = main(["plan", "--config", str(config_path), "--character", "Roshkosh", "--account", "admin", "--report", "plan.md"])
        self.assertEqual(code, 2)
        self.assertEqual(output.getvalue(), "")
        self.assertIn("plan.md", error.getvalue())

    @mock.patch("cmangos_expansion_transfer.cli.plan", side_effect=ValidationError("no target account named 'nobody'"))
    def test_an_ineligible_run_exits_3(self, mock_plan):
        with tempfile.TemporaryDirectory() as directory:
            config_path = Path(directory) / "config.toml"
            config_path.write_text(toml_stack("source", "tbc") + toml_stack("target", "classic"), encoding="utf-8")
            output = io.StringIO()
            error = io.StringIO()
            with contextlib.redirect_stdout(output):
                with contextlib.redirect_stderr(error):
                    code = main(["plan", "--config", str(config_path), "--character", "Roshkosh", "--account", "nobody", "--report", "plan.md"])
        self.assertEqual(code, 3)
        self.assertEqual(output.getvalue(), "")
        self.assertIn("nobody", error.getvalue())

    def test_a_missing_report_argument_exits_2(self):
        error = io.StringIO()
        with contextlib.redirect_stderr(error):
            with self.assertRaises(SystemExit) as caught:
                main(["plan", "--config", "config.toml", "--character", "Roshkosh", "--account", "admin"])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("--report", error.getvalue())


class ModuleEntryTest(unittest.TestCase):
    def test_python_m_help_lists_both_commands(self):
        module_run = subprocess.run([sys.executable, "-m", "cmangos_expansion_transfer", "--help"], capture_output=True, encoding="utf-8")
        self.assertEqual(module_run.returncode, 0)
        self.assertIn("validate", module_run.stdout)
        self.assertIn("plan", module_run.stdout)


class MissingCommandTest(unittest.TestCase):
    def test_no_command_exits_2_and_names_the_command_argument(self):
        error = io.StringIO()
        output = io.StringIO()
        with contextlib.redirect_stderr(error):
            with contextlib.redirect_stdout(output):
                with self.assertRaises(SystemExit) as caught:
                    main([])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("command", error.getvalue())
        self.assertEqual(output.getvalue(), "")


class ApplyCommandTest(unittest.TestCase):
    @mock.patch("cmangos_expansion_transfer.cli.apply")
    def test_an_apply_prints_the_copy_and_calls_apply(self, mock_apply):
        mock_apply.return_value = ApplySummary(
            character_name="Roshkosh",
            source_guid=189,
            target_guid=501,
            account_name="ADMIN",
            backup_path=Path("backup.sql"),
            rows_written=1113,
            tables_written=19,
        )
        for source, target in (("tbc", "classic"), ("classic", "tbc"), ("tbc", "wotlk"), ("wotlk", "tbc")):
            with self.subTest(source=source, target=target), tempfile.TemporaryDirectory() as directory:
                config_path = Path(directory) / "config.toml"
                config_path.write_text(toml_stack("source", source) + toml_stack("target", target), encoding="utf-8")
                report_path = Path(directory) / "plan.md"
                backup_path = Path(directory) / "backup.sql"
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    code = main([
                        "apply",
                        "--config", str(config_path),
                        "--character", "Roshkosh",
                        "--account", "admin",
                        "--report", str(report_path),
                        "--backup", str(backup_path),
                    ])
                self.assertEqual(code, 0)
                text = output.getvalue()
                self.assertIn("copy: Roshkosh (source GUID 189) -> target GUID 501", text)
                self.assertIn("  account: ADMIN", text)
                self.assertIn("  backup: backup.sql", text)
                self.assertIn("  written: 1113 rows in 19 tables", text)
                self.assertEqual(mock_apply.call_args.args[1:], ("Roshkosh", "admin", report_path, backup_path))

    @mock.patch("cmangos_expansion_transfer.cli.apply", side_effect=ConfigError("plan.md: reviewed report does not exist"))
    def test_an_apply_usage_error_exits_2(self, mock_apply):
        with tempfile.TemporaryDirectory() as directory:
            config_path = Path(directory) / "config.toml"
            config_path.write_text(toml_stack("source", "classic") + toml_stack("target", "tbc"), encoding="utf-8")
            output = io.StringIO()
            error = io.StringIO()
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(error):
                code = main([
                    "apply",
                    "--config", str(config_path),
                    "--character", "Roshkosh",
                    "--account", "admin",
                    "--report", "plan.md",
                    "--backup", "backup.sql",
                ])
        self.assertEqual(code, 2)
        self.assertEqual(output.getvalue(), "")
        self.assertIn("reviewed report", error.getvalue())

    @mock.patch("cmangos_expansion_transfer.cli.apply", side_effect=ValidationError("MaNGOS: the realm answers on 127.0.0.1:8087"))
    def test_an_apply_validation_error_exits_3(self, mock_apply):
        with tempfile.TemporaryDirectory() as directory:
            config_path = Path(directory) / "config.toml"
            config_path.write_text(toml_stack("source", "classic") + toml_stack("target", "tbc"), encoding="utf-8")
            output = io.StringIO()
            error = io.StringIO()
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(error):
                code = main([
                    "apply",
                    "--config", str(config_path),
                    "--character", "Roshkosh",
                    "--account", "admin",
                    "--report", "plan.md",
                    "--backup", "backup.sql",
                ])
        self.assertEqual(code, 3)
        self.assertEqual(output.getvalue(), "")
        self.assertIn("realm answers", error.getvalue())



if __name__ == "__main__":
    unittest.main()
