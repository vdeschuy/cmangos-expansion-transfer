"""Tests for the characters database dump."""

import subprocess
import tempfile
import unittest
from pathlib import Path

from cmangos_expansion_transfer.apply.backup_characters import require_complete_dump, write_characters_dump
from cmangos_expansion_transfer.db import DatabaseClient
from cmangos_expansion_transfer.errors import ConfigError, ValidationError
from tests.test_db import make_stack

COMPLETE_DUMP = b"-- MySQL dump\nCREATE TABLE `characters` (guid int);\n-- Dump completed on 2026-12-09\n"


class DumpRunner:
    """Stand-in for subprocess.run that writes the dump the client would have written."""

    def __init__(self, content=COMPLETE_DUMP, returncode=0, stderr="", error=None, write_file=True):
        self.content = content
        self.returncode = returncode
        self.stderr = stderr
        self.error = error
        self.write_file = write_file
        self.command = None

    def __call__(self, command, **kwargs):
        self.command = command
        self.encoding = kwargs.get("encoding")
        if self.error is not None:
            raise self.error
        if self.write_file:
            result_file = next(part for part in command if part.startswith("--result-file="))
            Path(result_file.split("=", 1)[1]).write_bytes(self.content)
        return subprocess.CompletedProcess(command, self.returncode, "", self.stderr)


class WriteCharactersDumpTest(unittest.TestCase):
    def make_client(self) -> DatabaseClient:
        return DatabaseClient(make_stack(), "/usr/bin/mariadb-dump")

    def test_the_dump_command_carries_credentials_and_the_database(self):
        with tempfile.TemporaryDirectory() as directory:
            backup_path = Path(directory) / "characters.sql"
            runner = DumpRunner()
            with self.make_client() as client:
                write_characters_dump(client, backup_path, "/usr/bin/mariadb-dump", runner)
                defaults_option = f"--defaults-extra-file={client.defaults_path}"
            self.assertIn(defaults_option, runner.command)
            self.assertIn("--protocol=TCP", runner.command)
            self.assertIn("--single-transaction", runner.command)
            self.assertIn(f"--result-file={backup_path}", runner.command)
            self.assertEqual(runner.command[-1], "tbccharacters")
            self.assertTrue(backup_path.exists())

    def test_the_dump_command_asks_for_utf8(self):
        with tempfile.TemporaryDirectory() as directory:
            backup_path = Path(directory) / "characters.sql"
            runner = DumpRunner()
            with self.make_client() as client:
                write_characters_dump(client, backup_path, "/usr/bin/mariadb-dump", runner)
        self.assertIn("--default-character-set=utf8", runner.command)
        self.assertEqual(runner.encoding, "utf-8")

    def test_a_failing_client_names_the_backup_path(self):
        with tempfile.TemporaryDirectory() as directory:
            backup_path = Path(directory) / "characters.sql"
            runner = DumpRunner(returncode=2, stderr="Access denied", write_file=False)
            with self.make_client() as client, self.assertRaises(ValidationError) as caught:
                write_characters_dump(client, backup_path, "/usr/bin/mariadb-dump", runner)
            self.assertIn("characters.sql: the dump failed: Access denied", str(caught.exception))

    def test_a_timeout_is_a_validation_error(self):
        with tempfile.TemporaryDirectory() as directory:
            backup_path = Path(directory) / "characters.sql"
            runner = DumpRunner(error=subprocess.TimeoutExpired("mariadb-dump", 600))
            with self.make_client() as client, self.assertRaises(ValidationError) as caught:
                write_characters_dump(client, backup_path, "/usr/bin/mariadb-dump", runner)
            self.assertIn("timed out", str(caught.exception))

    def test_a_missing_directory_is_a_config_error(self):
        with tempfile.TemporaryDirectory() as directory:
            backup_path = Path(directory) / "missing" / "characters.sql"
            with self.make_client() as client, self.assertRaises(ConfigError) as caught:
                write_characters_dump(client, backup_path, "/usr/bin/mariadb-dump", DumpRunner())
            self.assertIn("the directory does not exist", str(caught.exception))

    def test_an_existing_file_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            backup_path = Path(directory) / "characters.sql"
            backup_path.write_bytes(b"old")
            runner = DumpRunner()
            with self.make_client() as client, self.assertRaises(ConfigError) as caught:
                write_characters_dump(client, backup_path, "/usr/bin/mariadb-dump", runner)
            self.assertIn("already exists", str(caught.exception))
            self.assertIsNone(runner.command)

    def test_a_truncated_dump_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            backup_path = Path(directory) / "characters.sql"
            with self.make_client() as client, self.assertRaises(ValidationError) as caught:
                write_characters_dump(client, backup_path, "/usr/bin/mariadb-dump", DumpRunner(content=b"-- MySQL dump\nCREATE TABLE"))
            self.assertIn("incomplete", str(caught.exception))


    def test_a_failed_dump_leaves_no_partial_file(self):
        with tempfile.TemporaryDirectory() as directory:
            backup_path = Path(directory) / "characters.sql"
            with self.make_client() as client, self.assertRaises(ValidationError):
                write_characters_dump(client, backup_path, "/usr/bin/mariadb-dump", DumpRunner(content=b"-- truncated"))
            self.assertFalse(backup_path.exists())

    def test_a_failed_client_leaves_no_partial_file(self):
        with tempfile.TemporaryDirectory() as directory:
            backup_path = Path(directory) / "characters.sql"
            with self.make_client() as client, self.assertRaises(ValidationError):
                write_characters_dump(client, backup_path, "/usr/bin/mariadb-dump", DumpRunner(returncode=2, stderr="denied"))
            self.assertFalse(backup_path.exists())

class RequireCompleteDumpTest(unittest.TestCase):
    def test_a_complete_dump_passes(self):
        with tempfile.TemporaryDirectory() as directory:
            backup_path = Path(directory) / "characters.sql"
            backup_path.write_bytes(COMPLETE_DUMP)
            require_complete_dump(backup_path)

    def test_an_empty_dump_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            backup_path = Path(directory) / "characters.sql"
            backup_path.write_bytes(b"")
            with self.assertRaises(ValidationError):
                require_complete_dump(backup_path)

    def test_a_dump_without_the_completion_line_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            backup_path = Path(directory) / "characters.sql"
            backup_path.write_bytes(b"-- MySQL dump\n")
            with self.assertRaises(ValidationError) as caught:
                require_complete_dump(backup_path)
            self.assertIn("incomplete", str(caught.exception))

