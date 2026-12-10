#!/usr/bin/env bash
# Weekly refresh: download new draws, redo the analysis, rebuild app data, run tests.
# Run after the Saturday lotto draw (pension draws on Thursday are picked up too).
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/fetch_draws.py
python3 analysis/history_analysis.py > /dev/null
python3 scripts/build_app_data.py
node app/validate.mjs > /dev/null
echo "weekly update ok"
