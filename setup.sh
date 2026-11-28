#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python_bin=${BENCH_PYTHON:-"$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3.12"}
"$python_bin" -c 'import platform, sys; assert platform.machine()=="arm64" and sys.version_info[:2]==(3,12), "Use native arm64 Python 3.12"'
mkdir -p .cache/pip logs inputs
"$python_bin" -m venv .venv
.venv/bin/python -m pip --isolated install --index-url https://pypi.org/simple --cache-dir .cache/pip --only-binary=:all: -r requirements.lock
.venv/bin/python scripts/fetch.py
shasum -a 256 --check inputs/SHA256SUMS
