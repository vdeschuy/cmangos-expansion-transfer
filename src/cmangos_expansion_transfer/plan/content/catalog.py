from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property


@dataclass(frozen=True)
class ContentCategory:
    """What one stack knows about one reference category."""

    record_ids: frozenset[int]
    names_by_id: dict[int, str]

    @cached_property
    def ids_by_name(self) -> dict[str, tuple[int, ...]]:
        """Invert the names so a name resolves to its IDs without a scan."""
        ids_by_name: dict[str, list[int]] = {}
        for record_id, name in self.names_by_id.items():
            if name:
                ids_by_name.setdefault(name, []).append(record_id)
        return {name: tuple(sorted(record_ids)) for name, record_ids in ids_by_name.items()}


EMPTY_CONTENT_CATEGORY = ContentCategory(record_ids=frozenset(), names_by_id={})


@dataclass(frozen=True)
class ContentCatalog:
    """The reference records one stack knows, keyed by category."""

    categories: dict[str, ContentCategory]


def content_for_category(catalog: ContentCatalog, category: str) -> ContentCategory:
    """Return one category's records, or an empty set when the stack knows none."""
    return catalog.categories.get(category, EMPTY_CONTENT_CATEGORY)


def merge_catalogs(*catalogs: ContentCatalog) -> ContentCatalog:
    """Combine content catalogs into one, merging records of the same category."""
    categories: dict[str, ContentCategory] = {}
    for catalog in catalogs:
        for category, references in catalog.categories.items():
            existing = categories.get(category)
            if existing is None:
                categories[category] = references
                continue
            categories[category] = ContentCategory(
                record_ids=existing.record_ids | references.record_ids,
                names_by_id={**existing.names_by_id, **references.names_by_id},
            )
    return ContentCatalog(categories=categories)
