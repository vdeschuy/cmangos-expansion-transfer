from __future__ import annotations

import socket
from collections.abc import Callable
from dataclasses import dataclass

from ..db import DatabaseClient
from ..errors import ConfigError, ValidationError

REALM_QUERY = "SELECT id, name, address, port FROM realmlist"
REALM_PROBE_TIMEOUT_SECONDS = 2.0


@dataclass(frozen=True)
class RealmSummary:
    """One realm row: the address and port the client would use."""

    id: int
    name: str
    address: str
    port: int


def read_realms(client: DatabaseClient, realmd_db: str) -> tuple[RealmSummary, ...]:
    """Return every realm the target realmd lists."""
    realms = tuple(
        RealmSummary(id=int(realm_id), name=name, address=address, port=int(port))
        for realm_id, name, address, port in client.query(realmd_db, REALM_QUERY)
    )
    if not realms:
        raise ConfigError(f"{realmd_db}: the target realmd lists no realm, so the stopped server cannot be checked")
    return realms


def require_realms_stopped(
    realms: tuple[RealmSummary, ...],
    connect: Callable[[tuple[str, int], float], socket.socket] = socket.create_connection,
) -> None:
    """Raise when a realm answers on its world port, or when its address cannot be resolved."""
    for realm in realms:
        try:
            connection = connect((realm.address, realm.port), REALM_PROBE_TIMEOUT_SECONDS)
        except socket.gaierror as exc:
            raise ConfigError(f"{realm.name}: cannot resolve the realm address {realm.address!r}: {exc}") from exc
        except OSError:
            continue
        connection.close()
        raise ValidationError(f"{realm.name}: the realm answers on {realm.address}:{realm.port}; stop the server before copying")
