#!/usr/bin/env bash
# Weekly refresh: download new draws, redo the analysis, rebuild app data, run tests,
# then generate this week's picks (printed, and saved to app/picks.js and data/picks/).
# Finally bundles the page into dist/index.html, the single file that is published.
# Run right after the Thursday pension draw; it also covers the coming Saturday lotto round.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/fetch_draws.py
python3 analysis/history_analysis.py > /dev/null
python3 scripts/build_app_data.py
node app/validate.mjs > /dev/null
node scripts/make_weekly_picks.mjs
python3 scripts/bundle_page.py
echo "weekly update ok"
