#!/usr/bin/env bash
#
# check.sh - compile the package and run the standard-library test suite.

set -euo pipefail
cd "$(dirname "$0")"
exec python3 check.py
