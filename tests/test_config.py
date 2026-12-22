"""Tests for the TOML configuration model."""

import tempfile
import tomllib
import unittest
from pathlib import Path

from cmangos_expansion_transfer.config import build_config, load_config
from cmangos_expansion_transfer.expansion import Expansion
from cmangos_expansion_transfer.errors import ConfigError


def stack_data(expansion: str, **overrides):
    data = {
        "expansion": expansion,
        "host": "127.0.0.1",
        "port": 3306,
        "user": "mangos",
        "password": "secret",
        "characters_db": f"{expansion}characters",
        "world_db": f"{expansion}mangos",
        "realmd_db": f"{expansion}realmd",
        "core_path": "/srv/core",
        "dbc_path": "/srv/dbc",
    }
    data.update(overrides)
    return data


def valid_data():
    return {"source": stack_data("tbc"), "target": stack_data("classic")}


def toml_stack(section: str, expansion: str) -> str:
    return f"""
[{section}]
expansion = "{expansion}"
host = "127.0.0.1"
port = 3306
user = "mangos"
password = "secret"
characters_db = "{expansion}characters"
world_db = "{expansion}mangos"
realmd_db = "{expansion}realmd"
core_path = "/srv/core"
dbc_path = "/srv/dbc"
"""


class ConfigTest(unittest.TestCase):
    def assert_config_error(self, data, message):
        with self.assertRaises(ConfigError) as caught:
            build_config(data, Path("config.toml"))
        self.assertIn(message, str(caught.exception))

    def test_valid_config(self):
        config = build_config(valid_data(), Path("config.toml"))
        self.assertEqual(config.source.expansion, Expansion.TBC)
        self.assertEqual(config.target.expansion, Expansion.CLASSIC)
        self.assertEqual(config.source.port, 3306)
        self.assertIsNone(config.mysql_client)
        self.assertIsNone(config.mysql_dump_client)

    def test_unknown_section(self):
        data = valid_data()
        data["extra"] = {}
        self.assert_config_error(data, "unknown section 'extra'")

    def test_unknown_key(self):
        data = valid_data()
        data["source"]["extra"] = 1
        self.assert_config_error(data, "source.extra is unknown")

    def test_missing_section(self):
        data = valid_data()
        del data["target"]
        self.assert_config_error(data, "missing section 'target'")

    def test_missing_key(self):
        data = valid_data()
        del data["source"]["host"]
        self.assert_config_error(data, "source.host is missing")

    def test_target_reports_its_own_section(self):
        data = valid_data()
        data["target"]["port"] = "3306"
        self.assert_config_error(data, "target.port must be an integer")

    def test_section_must_be_a_table(self):
        data = valid_data()
        data["source"] = "not a table"
        self.assert_config_error(data, "source must be a table")

    def test_wrong_type(self):
        data = valid_data()
        data["source"]["host"] = 123
        self.assert_config_error(data, "source.host must be a string")

        data = valid_data()
        data["source"]["port"] = "3306"
        self.assert_config_error(data, "source.port must be an integer")

    def test_invalid_port(self):
        for port in (0, 65536, True):
            with self.subTest(port=port):
                data = valid_data()
                data["source"]["port"] = port
                self.assert_config_error(data, "source.port must be an integer between 1 and 65535")

    def test_empty_required_value(self):
        for key in ("host", "user", "characters_db", "world_db", "realmd_db", "core_path", "dbc_path",):
            with self.subTest(key=key):
                data = valid_data()
                data["source"][key] = ""
                self.assert_config_error(data, f"source.{key} must not be empty")

    def test_empty_password_is_allowed(self):
        data = valid_data()
        data["source"]["password"] = ""
        config = build_config(data, Path("config.toml"))
        self.assertEqual(config.source.password, "")

    def test_optional_clients(self):
        data = valid_data()
        self.assertIsNone(build_config(data, Path("config.toml")).mysql_client)
        self.assertIsNone(build_config(data, Path("config.toml")).mysql_dump_client)

        data["mysql_client"] = ""
        data["mysql_dump_client"] = ""
        parsed_config = build_config(data, Path("config.toml"))
        self.assertIsNone(parsed_config.mysql_client)
        self.assertIsNone(parsed_config.mysql_dump_client)

        data["mysql_client"] = "mariadb"
        data["mysql_dump_client"] = "/opt/mariadb/bin/mariadb-dump"
        parsed_config = build_config(data, Path("config.toml"))
        self.assertEqual(parsed_config.mysql_client, "mariadb")
        self.assertEqual(parsed_config.mysql_dump_client, "/opt/mariadb/bin/mariadb-dump")

        data["mysql_client"] = 123
        self.assert_config_error(data, "mysql_client must be a string")

        data["mysql_client"] = "mariadb"
        data["mysql_dump_client"] = 123
        self.assert_config_error(data, "mysql_dump_client must be a string")

    def test_expansion_values(self):
        data = valid_data()
        data["source"]["expansion"] = "wotlk"
        self.assertEqual(build_config(data, Path("config.toml")).source.expansion, Expansion.WOTLK)

        data["source"]["expansion"] = "vanilla"
        self.assert_config_error(data, "source.expansion must be one of")

    def test_tilde_expansion(self):
        data = valid_data()
        data["source"]["core_path"] = "~/core"
        config = build_config(data, Path("config.toml"))
        self.assertEqual(config.source.core_path, Path("~/core").expanduser())

    def test_relative_paths_use_the_config_folder(self):
        data = valid_data()
        data["source"]["core_path"] = "core"
        data["source"]["dbc_path"] = "dbc"
        config = build_config(data, Path("/srv/config.toml"))
        self.assertEqual(config.source.core_path, Path("/srv/core"))
        self.assertEqual(config.source.dbc_path, Path("/srv/dbc"))

    def test_password_is_hidden_from_repr(self):
        config = build_config(valid_data(), Path("config.toml"))
        self.assertEqual(config.source.password, "secret")
        self.assertNotIn("secret", repr(config))
        self.assertNotIn("secret", repr(config.source))
        self.assertNotIn("secret", repr(config.target))

    def test_load_config(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            path.write_text(toml_stack("source", "tbc") + toml_stack("target", "classic"))
            config = load_config(path)
        self.assertEqual(config.source.expansion, Expansion.TBC)
        self.assertEqual(config.target.expansion, Expansion.CLASSIC)

    def test_load_config_missing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.toml"
            with self.assertRaises(ConfigError) as caught:
                load_config(path)
        self.assertIn("cannot read config", str(caught.exception))

    def test_example_config_has_both_sections(self):
        path = Path(__file__).resolve().parents[1] / "config.example.toml"
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(set(data), {"mysql_client", "mysql_dump_client", "source", "target"})

    def test_load_config_invalid_toml(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            path.write_text("not toml")
            with self.assertRaises(ConfigError) as caught:
                load_config(path)
        self.assertIn("invalid TOML", str(caught.exception))

    def test_load_config_reads_utf8(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            text = (toml_stack("source", "tbc") + toml_stack("target", "classic")).replace('host = "127.0.0.1"', 'host = "münchen"', 1)
            path.write_text(text, encoding="utf-8")
            config = load_config(path)
        self.assertEqual(config.source.host, "münchen")

    def test_load_config_rejects_undecodable_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            path.write_bytes(b'host = "\xff"\n')
            with self.assertRaises(ConfigError) as caught:
                load_config(path)
        self.assertIn("cannot read config", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
