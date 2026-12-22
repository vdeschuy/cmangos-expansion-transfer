from __future__ import annotations

from dataclasses import dataclass

from ..db import DatabaseClient
from ..errors import ValidationError

PLAYER_CREATE_INFO_QUERY = """SELECT map, zone, position_x, position_y, position_z, orientation
FROM playercreateinfo
WHERE race = {race} AND `class` = {class_id}"""


@dataclass(frozen=True)
class StartLocation:
    """The target's start position for one race and class."""

    map_id: str
    zone_id: str
    position_x: str
    position_y: str
    position_z: str
    orientation: str

    @property
    def description(self) -> str:
        """How the report names this location."""
        return f"map {self.map_id}, zone {self.zone_id}, ({self.position_x}, {self.position_y}, {self.position_z}), facing {self.orientation}"


def read_start_location(client: DatabaseClient, world_db: str, race: int, class_id: int) -> StartLocation:
    """Return the target's start location, raising ValidationError when the row is missing."""
    rows = client.query(world_db, PLAYER_CREATE_INFO_QUERY.format(race=race, class_id=class_id))
    if not rows:
        raise ValidationError(f"the target world database has no playercreateinfo row for race {race} and class {class_id}")
    map_id, zone_id, position_x, position_y, position_z, orientation = rows[0]
    return StartLocation(map_id, zone_id, position_x, position_y, position_z, orientation)
