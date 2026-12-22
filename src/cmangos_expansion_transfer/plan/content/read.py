from __future__ import annotations

from pathlib import Path

from ...db import DatabaseClient, sql_text_literal
from ...dbc import NAME_FIELD_INDEXES, read_record_ids, read_record_names
from ...expansion import Expansion
from .catalog import ContentCategory, ContentCatalog

DBC_FILES_BY_CATEGORY = {
    "spell": "Spell.dbc",
    "faction": "Faction.dbc",
    "taxinode": "TaxiNodes.dbc",
    "title": "CharTitles.dbc",
    "skill": "SkillLine.dbc",
    "random_property": "ItemRandomProperties.dbc",
    "enchant": "SpellItemEnchantment.dbc",
}

WORLD_NAME_SOURCES_BY_CATEGORY = {
    "item": ("item_template", "name"),
    "quest": ("quest_template", "Title"),
    "creature": ("creature_template", "name"),
}


def read_dbc_catalog(dbc_directory: Path, expansion: Expansion) -> ContentCatalog:
    """Read every reference DBC file one stack provides."""
    categories: dict[str, ContentCategory] = {}
    for category, dbc_file_name in DBC_FILES_BY_CATEGORY.items():
        dbc_file_path = dbc_directory / dbc_file_name
        if not dbc_file_path.is_file():
            categories[category] = ContentCategory(record_ids=frozenset(), names_by_id={})
            continue
        names_by_id: dict[int, str] = {}
        if dbc_file_name in NAME_FIELD_INDEXES[expansion]:
            names_by_id = read_record_names(dbc_file_path, NAME_FIELD_INDEXES[expansion][dbc_file_name])
        categories[category] = ContentCategory(
            record_ids=frozenset(read_record_ids(dbc_file_path)),
            names_by_id=names_by_id,
        )
    return ContentCatalog(categories=categories)


def read_world_catalog(
    client: DatabaseClient,
    world_db: str,
    candidate_ids_by_category: dict[str, frozenset[int]],
    names_by_category: dict[str, dict[int, str]] = {},
) -> ContentCatalog:
    """Return the world records this database confirms among the candidate IDs, with each record's name, widened by any name given."""
    categories: dict[str, ContentCategory] = {}
    for category, (table_name, name_column) in WORLD_NAME_SOURCES_BY_CATEGORY.items():
        wanted_ids = sorted(candidate_ids_by_category.get(category, frozenset()))
        source_names = names_by_category.get(category, {})
        wanted_names = sorted({name for name in source_names.values() if name})
        condition = _world_lookup_condition(name_column, wanted_ids, wanted_names)
        if condition is None:
            continue
        rows = client.query(world_db, f"SELECT entry, {name_column} FROM {table_name} WHERE {condition}")
        names_by_id = {int(entry): name for entry, name in rows}
        categories[category] = ContentCategory(record_ids=frozenset(names_by_id), names_by_id=names_by_id)
    return ContentCatalog(categories=categories)


def _world_lookup_condition(name_column: str, wanted_ids: list[int], wanted_names: list[str]) -> str | None:
    """Return the WHERE condition matching either the wanted IDs or the wanted names, or None when nothing is wanted."""
    conditions = []
    if wanted_ids:
        conditions.append(f"entry IN ({', '.join(str(record_id) for record_id in wanted_ids)})")
    if wanted_names:
        conditions.append(f"{name_column} IN ({', '.join(sql_text_literal(name) for name in wanted_names)})")
    return " OR ".join(conditions) or None
