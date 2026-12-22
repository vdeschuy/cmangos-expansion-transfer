"""Smoke tests for the package skeleton."""

import unittest

from cmangos_expansion_transfer.errors import (ConfigError, DbcError, DbError, TransferError, ValidationError,)


class SkeletonTest(unittest.TestCase):
    def test_expected_errors_have_exit_codes(self):
        self.assertEqual(TransferError.exit_code, 1)
        self.assertEqual(ConfigError.exit_code, 2)
        self.assertEqual(ValidationError.exit_code, 3)
        self.assertEqual(DbError.exit_code, 3)
        self.assertEqual(DbcError.exit_code, 3)


if __name__ == "__main__":
    unittest.main()
