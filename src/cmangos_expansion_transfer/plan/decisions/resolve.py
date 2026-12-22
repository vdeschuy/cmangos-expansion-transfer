from __future__ import annotations

from dataclasses import dataclass

from .model import Outcome
from ..content.catalog import ContentCategory, ContentCatalog, content_for_category


@dataclass(frozen=True)
class ReferenceDecision:
    """The decision for one source reference ID, with the target ID when mapped."""

    outcome: Outcome
    target_id: int | None = None


def resolve_reference(category: str, source_record_id: int, source_catalog: ContentCatalog, target_catalog: ContentCatalog) -> ReferenceDecision:
    """Decide what happens to one source reference ID against the target catalog."""
    source_record_name = record_name(source_catalog, category, source_record_id) or None
    target_content_for_category = content_for_category(target_catalog, category)
    if source_record_id in target_content_for_category.record_ids:
        target_record_name = target_content_for_category.names_by_id.get(source_record_id) or None
        if source_record_name is None or target_record_name is None or source_record_name == target_record_name:
            return ReferenceDecision(Outcome.KEPT, source_record_id)
    target_id = _unique_target_id_for_name(target_content_for_category, source_record_name)
    if target_id is None:
        return ReferenceDecision(Outcome.DROPPED)
    return ReferenceDecision(Outcome.MAPPED, target_id)


def record_name(catalog: ContentCatalog, category: str, record_id: int) -> str:
    """Return the record's name, or an empty string when the catalog has none."""
    return content_for_category(catalog, category).names_by_id.get(record_id, "")


def _unique_target_id_for_name(target_content_for_category: ContentCategory, source_name: str | None) -> int | None:
    if source_name is None:
        return None
    matching_ids = target_content_for_category.ids_by_name.get(source_name, ())
    return matching_ids[0] if len(matching_ids) == 1 else None
