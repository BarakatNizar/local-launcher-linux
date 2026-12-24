#!/usr/bin/env bash
set -euo pipefail
for script in scripts/*.sh; do bash -n "$script"; done
python -m compileall -q src tests
python -m pytest -q
