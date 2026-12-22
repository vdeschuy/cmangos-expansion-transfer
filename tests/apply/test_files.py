"""Tests for the output file checks."""

import tempfile
import unittest
from pathlib import Path

from cmangos_expansion_transfer.apply.files import require_absent, require_parent_directory
from cmangos_expansion_transfer.errors import ConfigError


class RequireAbsentTest(unittest.TestCase):
    def test_a_free_path_passes(self):
        with tempfile.TemporaryDirectory() as directory:
            require_absent(Path(directory) / "backup.sql")

    def test_an_existing_file_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            backup_path = Path(directory) / "backup.sql"
            backup_path.write_text("old", encoding="utf-8")
            with self.assertRaises(ConfigError) as caught:
                require_absent(backup_path)
            self.assertIn("backup.sql: file already exists", str(caught.exception))


class RequireParentDirectoryTest(unittest.TestCase):
    def test_an_existing_directory_passes(self):
        with tempfile.TemporaryDirectory() as directory:
            require_parent_directory(Path(directory) / "backup.sql")

    def test_a_missing_directory_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            backup_path = Path(directory) / "missing" / "backup.sql"
            with self.assertRaises(ConfigError) as caught:
                require_parent_directory(backup_path)
            self.assertIn("the directory does not exist", str(caught.exception))
