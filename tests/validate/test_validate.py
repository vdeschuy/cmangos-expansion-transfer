"""Tests for the cross-stack validation rules."""

import contextlib
import unittest
from pathlib import Path
from unittest import mock

import cmangos_expansion_transfer.validate.command as validate_module
from cmangos_expansion_transfer.config import Config, build_config
from cmangos_expansion_transfer.errors import DbError, DbcError, ValidationError
from cmangos_expansion_transfer.expansion import Expansion
from cmangos_expansion_transfer.validate.schema import SchemaVersions, VersionExpectations
from cmangos_expansion_transfer.validate import StackReport, ValidationReport, require_distinct_characters_databases, require_supported_transfer, validate_stacks
from tests.test_config import stack_data


def make_config(source: Expansion = Expansion.TBC, target: Expansion = Expansion.CLASSIC, **target_overrides) -> Config:
    return build_config({"source": stack_data(source), "target": stack_data(target, **target_overrides)}, Path("config.toml"))


class RequireSupportedTransferTest(unittest.TestCase):
    def test_tbc_source_and_classic_target_pass(self):
        require_supported_transfer(make_config(Expansion.TBC, Expansion.CLASSIC))

    def test_classic_source_and_tbc_target_pass(self):
        require_supported_transfer(make_config(Expansion.CLASSIC, Expansion.TBC))

    def test_tbc_source_and_wotlk_target_pass(self):
        require_supported_transfer(make_config(Expansion.TBC, Expansion.WOTLK))

    def test_wotlk_source_and_tbc_target_pass(self):
        require_supported_transfer(make_config(Expansion.WOTLK, Expansion.TBC))

    def test_unsupported_pair_names_both_expansions(self):
        unsupported_pairs = (
            (Expansion.CLASSIC, Expansion.CLASSIC),
            (Expansion.CLASSIC, Expansion.WOTLK),
            (Expansion.TBC, Expansion.TBC),
            (Expansion.WOTLK, Expansion.CLASSIC),
            (Expansion.WOTLK, Expansion.WOTLK),
        )
        for source, target in unsupported_pairs:
            with self.subTest(source=source, target=target):
                with self.assertRaises(ValidationError) as caught:
                    require_supported_transfer(make_config(source, target))
                self.assertIn(f"from {source} to {target}", str(caught.exception))


class RequireDistinctCharactersDatabasesTest(unittest.TestCase):
    def test_different_characters_databases_pass(self):
        require_distinct_characters_databases(make_config())

    def test_same_database_name_on_a_different_port_passes(self):
        require_distinct_characters_databases(make_config(characters_db="tbccharacters", port=3307))

    def test_same_database_name_on_a_different_host_passes(self):
        require_distinct_characters_databases(make_config(characters_db="tbccharacters", host="otherhost"))

    def test_same_characters_database_fails_and_names_it(self):
        with self.assertRaises(ValidationError) as caught:
            require_distinct_characters_databases(make_config(characters_db="tbccharacters"))
        message = str(caught.exception)
        self.assertIn("tbccharacters", message)
        self.assertIn("127.0.0.1:3306", message)


TBC_REPORT = StackReport(Expansion.TBC, "TBC-DB v1.11", "required_s2493", "required_s2500", "ACID 2.4.3")
CLASSIC_REPORT = StackReport(Expansion.CLASSIC, "Classic DB v1.12", "required_s2490", "required_s2501", "")
WOTLK_REPORT = StackReport(Expansion.WOTLK, "WoTLKDB v1.9", "required_s2500", "required_s2501", "")


class ValidateTest(unittest.TestCase):
    @mock.patch.object(validate_module, "_validate_stack", side_effect=[TBC_REPORT, CLASSIC_REPORT])
    @mock.patch.object(validate_module, "open_stack_clients", return_value=contextlib.nullcontext((mock.MagicMock(), mock.MagicMock())))
    def test_returns_both_stack_reports(self, find_client, validate_stack):
        report = validate_module.validate(make_config())
        self.assertEqual(report, ValidationReport(source=TBC_REPORT, target=CLASSIC_REPORT))

    @mock.patch.object(validate_module, "_validate_stack", side_effect=[CLASSIC_REPORT, TBC_REPORT])
    @mock.patch.object(validate_module, "open_stack_clients", return_value=contextlib.nullcontext((mock.MagicMock(), mock.MagicMock())))
    def test_classic_source_and_tbc_target_validate_in_order(self, find_client, validate_stack):
        report = validate_module.validate(make_config(Expansion.CLASSIC, Expansion.TBC))
        self.assertEqual(report, ValidationReport(source=CLASSIC_REPORT, target=TBC_REPORT))

    @mock.patch.object(validate_module, "_validate_stack", side_effect=[TBC_REPORT, WOTLK_REPORT])
    @mock.patch.object(validate_module, "open_stack_clients", return_value=contextlib.nullcontext((mock.MagicMock(), mock.MagicMock())))
    def test_tbc_source_and_wotlk_target_validate_in_order(self, find_client, validate_stack):
        report = validate_module.validate(make_config(Expansion.TBC, Expansion.WOTLK))
        self.assertEqual(report, ValidationReport(source=TBC_REPORT, target=WOTLK_REPORT))

    @mock.patch.object(validate_module, "_validate_stack", side_effect=[WOTLK_REPORT, TBC_REPORT])
    @mock.patch.object(validate_module, "open_stack_clients", return_value=contextlib.nullcontext((mock.MagicMock(), mock.MagicMock())))
    def test_wotlk_source_and_tbc_target_validate_in_order(self, find_client, validate_stack):
        report = validate_module.validate(make_config(Expansion.WOTLK, Expansion.TBC))
        self.assertEqual(report, ValidationReport(source=WOTLK_REPORT, target=TBC_REPORT))

    @mock.patch.object(validate_module, "_validate_stack")
    def test_unsupported_pair_fails_before_any_stack_is_read(self, validate_stack):
        with self.assertRaises(ValidationError):
            validate_module.validate(make_config(Expansion.CLASSIC, Expansion.CLASSIC))
        validate_stack.assert_not_called()

    @mock.patch.object(validate_module, "_validate_stack")
    def test_shared_characters_database_fails_before_any_stack_is_read(self, validate_stack):
        with self.assertRaises(ValidationError):
            validate_module.validate(make_config(characters_db="tbccharacters"))
        validate_stack.assert_not_called()

    @mock.patch.object(validate_module, "_validate_stack", side_effect=[TBC_REPORT, ValidationError("classic.dbc: missing")])
    @mock.patch.object(validate_module, "open_stack_clients", return_value=contextlib.nullcontext((mock.MagicMock(), mock.MagicMock())))
    def test_error_from_the_second_stack_propagates(self, find_client, validate_stack):
        with self.assertRaises(ValidationError):
            validate_module.validate(make_config())

    @mock.patch.object(validate_module, "_validate_stack")
    @mock.patch.object(validate_module, "open_stack_clients", side_effect=DbError("no MySQL client found: install mariadb or mysql, or set mysql_client"))
    def test_missing_client_fails_before_any_stack_is_read(self, find_client, validate_stack):
        with self.assertRaises(DbError) as caught:
            validate_module.validate(make_config())
        validate_stack.assert_not_called()
        self.assertIn("no MySQL client", str(caught.exception))


class ValidateStackTest(unittest.TestCase):
    def setUp(self):
        self.stack = make_config().source
        self.expected = VersionExpectations(Expansion.TBC, "TBC-DB", "required_s2493", "required_s2500", "required_s2494")
        self.versions = SchemaVersions("TBC-DB v1.11", "ACID 2.4.3", frozenset({"required_s2493"}), frozenset({"required_s2500"}), frozenset({"required_s2494"}))
        self.fake_client = mock.MagicMock()

    def validate_stack(self, *, versions=None, read_versions_options=None, require_dbc_set_options=None):
        versions = versions or self.versions
        read_versions_options = read_versions_options or {"return_value": versions}
        require_dbc_set_options = require_dbc_set_options or {"return_value": [mock.Mock() for _ in range(8)]}
        with (
            mock.patch.object(validate_module, "determine_version_expectations", return_value=self.expected),
            mock.patch.object(validate_module, "DatabaseClient", return_value=self.fake_client),
            mock.patch.object(validate_module, "read_versions", **read_versions_options),
            mock.patch.object(validate_module, "require_dbc_set", **require_dbc_set_options),
        ):
            return validate_module._validate_stack(self.stack, "/usr/bin/mariadb")

    def test_builds_the_report_from_schema_and_dbc_results(self):
        report = self.validate_stack()
        self.assertEqual(report, TBC_REPORT)

    def test_schema_mismatch_is_raisjed_before_the_dbc_check(self):
        versions = SchemaVersions("TBC-DB v1.11", "ACID 2.4.3", frozenset(), frozenset({"required_s2500"}), frozenset({"required_s2494"}))
        with self.assertRaises(ValidationError) as caught:
            self.validate_stack(versions=versions)
        self.assertIn("tbc.characters", str(caught.exception))

    def test_database_error_propagates(self):
        with self.assertRaises(DbError):
            self.validate_stack(read_versions_options={"side_effect": DbError("tbc characters: connection refused")})

    def test_dbc_error_propagates(self):
        with self.assertRaises(DbcError) as caught:
            self.validate_stack(require_dbc_set_options={"side_effect": DbcError("classic.dbc: missing Spell.dbc")})
        self.assertIn("classic.dbc", str(caught.exception))


class ValidateStacksTest(unittest.TestCase):
    @mock.patch.object(validate_module, "_validate_stack", side_effect=[TBC_REPORT, CLASSIC_REPORT])
    @mock.patch.object(validate_module, "DatabaseClient", side_effect=AssertionError("must not open a client"))
    def test_uses_the_clients_it_is_given(self, database_client, validate_stack):
        source_client = mock.Mock()
        target_client = mock.Mock()
        report = validate_stacks(make_config(), source_client, target_client)
        self.assertEqual(report, ValidationReport(source=TBC_REPORT, target=CLASSIC_REPORT))
        self.assertIs(validate_stack.call_args_list[0].args[1], source_client)
        self.assertIs(validate_stack.call_args_list[1].args[1], target_client)
