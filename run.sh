#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export HF_HOME="$PWD/.cache/huggingface" XDG_CACHE_HOME="$PWD/.cache" HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 TOKENIZERS_PARALLELISM=false PYTHONUNBUFFERED=1
mkdir -p logs results .cache/prefix
mode=${1:-all}
if [[ "$mode" == all ]]; then
  target=${2:-results/run-$(date +%Y%m%d-%H%M%S)}
  "$0" smoke "$target/smoke"
  test -f "$target/smoke/agreement.json"
  "$0" main "$target/main"
  "$0" report "$target/main"
  .venv/bin/python scripts/checkpoint.py "$target/main" "$target/demo"
  "$0" demo "$target/demo"
elif [[ "$mode" == report ]]; then
  .venv/bin/python scripts/report.py "$2"
else
  target=${2:-results/$mode-$(date +%Y%m%d-%H%M%S)}
  mkdir -p "$target"
  .venv/bin/python scripts/bench.py "$mode" "$target" 2>&1 | tee -a "$target/run.log"
  if [[ "$mode" == demo ]]; then
    .venv/bin/python scripts/demo_report.py "$target"
  fi
fi
