"""Tests for the CMaNGOS expansion transfer tool."""

from cmangos_expansion_transfer.plan.content import ContentCategory, ContentCatalog


def make_catalog(
    ids_by_category: dict[str, frozenset[int]] | None = None,
    names_by_category: dict[str, dict[int, str]] | None = None,
) -> ContentCatalog:
    """Build a reference index from per-category ID sets and name maps."""
    ids_by_category = ids_by_category or {}
    names_by_category = names_by_category or {}
    return ContentCatalog(categories={
        category: ContentCategory(
            record_ids=ids_by_category.get(category, frozenset()),
            names_by_id=names_by_category.get(category, {}),
        )
        for category in set(ids_by_category) | set(names_by_category)
    })
