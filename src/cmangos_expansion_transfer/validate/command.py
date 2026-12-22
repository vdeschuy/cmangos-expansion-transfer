from __future__ import annotations

from dataclasses import dataclass

from ..config import Config, StackConfig
from ..db import DatabaseClient, open_stack_clients
from ..dbc import require_dbc_set
from ..errors import ValidationError
from ..expansion import Expansion
from .schema import determine_version_expectations, read_versions, require_current_versions

# Expansion pairs this version of the tool accepts
SUPPORTED_PAIRS = frozenset({
    (Expansion.TBC, Expansion.CLASSIC),
    (Expansion.CLASSIC, Expansion.TBC),
    (Expansion.TBC, Expansion.WOTLK),
    (Expansion.WOTLK, Expansion.TBC),
})


@dataclass(frozen=True)
class StackReport:
    """What validation found for one stack."""

    expansion: Expansion
    world_version: str
    characters_required: str
    realmd_required: str
    creature_ai_version: str


@dataclass(frozen=True)
class ValidationReport:
    """The two stacks after both passed validation."""

    source: StackReport
    target: StackReport


def validate(config: Config) -> ValidationReport:
    """Validate both stacks and return their report, raising ValidationError on the first problem."""
    require_valid_config(config)
    with open_stack_clients(config) as (source_client, target_client):
        return validate_stacks(config, source_client, target_client)


def require_valid_config(config: Config) -> None:
    """Raise ValidationError unless the pair is supported and the stacks are distinct."""
    require_supported_transfer(config)
    require_distinct_characters_databases(config)


def require_supported_transfer(config: Config) -> None:
    """Raise ValidationError unless the configured pair is one this version supports."""
    pair = (config.source.expansion, config.target.expansion)
    if pair not in SUPPORTED_PAIRS:
        raise ValidationError(f"unsupported transfer from {pair[0]} to {pair[1]}")


def require_distinct_characters_databases(config: Config) -> None:
    """Raise ValidationError when both stacks point at the same characters database."""
    source = config.source
    target = config.target
    if (source.host, source.port, source.characters_db) == (target.host, target.port, target.characters_db):
        raise ValidationError(f"source and target use the same characters database {source.characters_db!r} on {source.host}:{source.port}")


def validate_stacks(config: Config, source_client: DatabaseClient, target_client: DatabaseClient) -> ValidationReport:
    """Validate both stacks through clients the caller already holds open."""
    return ValidationReport(
        source=_validate_stack(config.source, source_client),
        target=_validate_stack(config.target, target_client),
    )


def _validate_stack(stack: StackConfig, client: DatabaseClient) -> StackReport:
    version_expectations = determine_version_expectations(stack)
    actual_versions = read_versions(client, stack)
    require_current_versions(actual_versions, version_expectations)
    require_dbc_set(stack.dbc_path, stack.expansion)
    return StackReport(
        expansion=stack.expansion,
        world_version=actual_versions.world_version,
        characters_required=version_expectations.characters_required,
        realmd_required=version_expectations.realmd_required,
        creature_ai_version=actual_versions.creature_ai_version,
    )
