"""Compile the package and run the standard-library test suite on any platform."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE_PATH = ROOT / "src"
TEST_PATH = ROOT / "tests"
BYTECODE_CACHE_PATH = Path(tempfile.gettempdir()) / "cmangos-expansion-transfer-pycache"


def main() -> int:
    """Compile and test the tree, returning the first failing command's code."""
    print("Compiling...", flush=True)
    compile_code = _run_module("compileall", "-q", str(SOURCE_PATH), str(TEST_PATH))
    if compile_code != 0:
        return compile_code
    print("Testing...", flush=True)
    return _run_module("unittest", "discover", "-s", str(TEST_PATH), "-t", str(ROOT))


def _run_module(module_name: str, *module_arguments: str) -> int:
    environment = os.environ.copy()
    environment["PYTHONPATH"] = _with_source_path(environment.get("PYTHONPATH"))
    environment["PYTHONPYCACHEPREFIX"] = str(BYTECODE_CACHE_PATH)
    completed = subprocess.run([sys.executable, "-m", module_name, *module_arguments], cwd=ROOT, env=environment)
    return completed.returncode


def _with_source_path(existing_pythonpath: str | None) -> str:
    if not existing_pythonpath:
        return str(SOURCE_PATH)
    return f"{SOURCE_PATH}{os.pathsep}{existing_pythonpath}"


if __name__ == "__main__":
    raise SystemExit(main())
