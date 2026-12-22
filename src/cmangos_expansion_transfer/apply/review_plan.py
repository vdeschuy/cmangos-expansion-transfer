from __future__ import annotations

from pathlib import Path

from ..errors import ConfigError, ValidationError
from ..plan.model import CharacterPlan
from ..plan.report import render_report


def read_reviewed_report(report_path: Path) -> bytes:
    """Return the reviewed report's bytes, refusing a missing or unreadable file."""
    report_path = Path(report_path)
    try:
        return report_path.read_bytes()
    except FileNotFoundError as exc:
        raise ConfigError(f"{report_path}: reviewed report does not exist") from exc
    except OSError as exc:
        raise ConfigError(f"{report_path}: cannot read the reviewed report: {exc.strerror or exc}") from exc


def require_reviewed_report(character_plan: CharacterPlan, report_path: Path, reviewed_bytes: bytes) -> None:
    """Refuse when the plan rebuilt now no longer matches the report the admin reviewed."""
    if render_report(character_plan).encode("utf-8") == reviewed_bytes:
        return
    raise ValidationError(f"{report_path}: the rebuilt plan does not match the reviewed report; plan again and review the new report")
