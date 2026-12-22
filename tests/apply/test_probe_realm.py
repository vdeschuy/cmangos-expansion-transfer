"""Tests for the realm world-port probe."""

import socket
import unittest

from cmangos_expansion_transfer.apply.probe_realm import RealmSummary, read_realms, require_realms_stopped
from cmangos_expansion_transfer.errors import ConfigError, ValidationError

REALMS = (
    RealmSummary(id=1, name="MaNGOS", address="127.0.0.1", port=8087),
)


class FakeClient:
    def __init__(self, rows):
        self.rows = rows
        self.database = None

    def query(self, database, sql):
        self.database = database
        return self.rows


class FakeConnection:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


class AnsweringConnect:
    """A connect that behaves as if the realm is running."""

    def __init__(self):
        self.called = None
        self.connection = FakeConnection()

    def __call__(self, address, timeout):
        self.called = (address, timeout)
        return self.connection


class RefusingConnect:
    def __call__(self, address, timeout):
        raise ConnectionRefusedError("refused")


class TimingOutConnect:
    def __call__(self, address, timeout):
        raise TimeoutError("timed out")


class UnresolvableConnect:
    def __call__(self, address, timeout):
        raise socket.gaierror("name not known")


class ReadRealmsTest(unittest.TestCase):
    def test_the_realm_rows_are_returned(self):
        client = FakeClient([["1", "MaNGOS", "127.0.0.1", "8087"]])
        self.assertEqual(read_realms(client, "classicrealmd"), REALMS)
        self.assertEqual(client.database, "classicrealmd")

    def test_a_realmd_without_realms_is_a_config_error(self):
        with self.assertRaises(ConfigError) as caught:
            read_realms(FakeClient([]), "classicrealmd")
        self.assertIn("lists no realm", str(caught.exception))


class RequireRealmsStoppedTest(unittest.TestCase):
    def test_an_answering_realm_stops_the_run(self):
        connect = AnsweringConnect()
        with self.assertRaises(ValidationError) as caught:
            require_realms_stopped(REALMS, connect)
        self.assertEqual(connect.called, (("127.0.0.1", 8087), 2.0))
        self.assertIn("MaNGOS", str(caught.exception))
        self.assertIn("127.0.0.1:8087", str(caught.exception))
        self.assertTrue(connect.connection.closed)

    def test_a_refused_connection_counts_as_stopped(self):
        require_realms_stopped(REALMS, RefusingConnect())

    def test_a_timeout_counts_as_stopped(self):
        require_realms_stopped(REALMS, TimingOutConnect())

    def test_an_unresolvable_address_is_a_config_error(self):
        with self.assertRaises(ConfigError) as caught:
            require_realms_stopped(REALMS, UnresolvableConnect())
        self.assertIn("MaNGOS", str(caught.exception))
        self.assertIn("127.0.0.1", str(caught.exception))

    def test_every_realm_is_probed(self):
        second = RealmSummary(id=2, name="Second", address="127.0.0.1", port=8088)

        class FirstRefusedSecondAnswers:
            def __init__(self):
                self.calls = 0

            def __call__(self, address, timeout):
                self.calls += 1
                if self.calls == 1:
                    raise ConnectionRefusedError("refused")
                return FakeConnection()

        with self.assertRaises(ValidationError) as caught:
            require_realms_stopped((REALMS[0], second), FirstRefusedSecondAnswers())
        self.assertIn("Second", str(caught.exception))
