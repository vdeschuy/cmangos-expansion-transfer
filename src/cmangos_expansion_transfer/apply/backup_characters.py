from __future__ import annotations

import os
import subprocess
from collections.abc import Callable
from pathlib import Path

from ..db import CLIENT_CHARACTER_SET_OPTION, DatabaseClient
from ..errors import ValidationError
from .files import require_absent, require_parent_directory

DUMP_TIMEOUT_SECONDS = 600
DUMP_COMPLETION_MARKER = b"-- Dump completed"
DUMP_TAIL_BYTES = 4096


def write_characters_dump(
    client: DatabaseClient,
    backup_path: Path,
    client_path: str,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> None:
    """Dump every table of the target characters database to *backup_path*."""
    backup_path = Path(backup_path)
    require_parent_directory(backup_path)
    require_absent(backup_path)
    command = [
        client_path,
        f"--defaults-extra-file={client.defaults_path}",
        "--protocol=TCP",
        CLIENT_CHARACTER_SET_OPTION,
        "--single-transaction",
        f"--result-file={backup_path}",
        client.stack.characters_db,
    ]
    context = f"{client.stack.expansion} {client.stack.characters_db}"
    completed = False
    try:
        dump_run = runner(command, capture_output=True, text=True, encoding="utf-8", timeout=DUMP_TIMEOUT_SECONDS)
        if dump_run.returncode != 0:
            client_error = dump_run.stderr.strip() or f"client exited with {dump_run.returncode}"
            raise ValidationError(f"{backup_path}: the dump failed: {client_error}")
        require_complete_dump(backup_path)
        completed = True
    except subprocess.TimeoutExpired as exc:
        raise ValidationError(f"{context}: dump timed out after {DUMP_TIMEOUT_SECONDS} seconds") from exc
    except OSError as exc:
        raise ValidationError(f"{context}: cannot run {client_path}: {exc}") from exc
    finally:
        if not completed:
            backup_path.unlink(missing_ok=True)


def require_complete_dump(backup_path: Path) -> None:
    """Refuse an empty or truncated dump by looking for the client's completion line."""
    backup_path = Path(backup_path)
    try:
        with backup_path.open("rb") as dump_file:
            dump_file.seek(0, os.SEEK_END)
            size = dump_file.tell()
            dump_file.seek(max(0, size - DUMP_TAIL_BYTES))
            tail = dump_file.read()
    except OSError as exc:
        raise ValidationError(f"{backup_path}: cannot read the backup: {exc.strerror or exc}") from exc
    if size == 0 or DUMP_COMPLETION_MARKER not in tail:
        raise ValidationError(f"{backup_path}: the dump is incomplete")
