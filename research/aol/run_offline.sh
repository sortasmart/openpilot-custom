#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
export PYTHONPATH="$PWD:$PWD/opendbc_repo:$PWD/research/aol/motion"
export PYTHONDONTWRITEBYTECODE=1
out=$(mktemp -d)
python3 -m unittest discover -s research/aol
python3 research/aol/intent_preview.py
python3 research/aol/motion/check_controller.py
python3 research/aol/motion/check_replay.py
python3 research/aol/check_engagement.py
python3 research/aol/motion/transition_counts.py
python3 research/aol/build_simulator.py "$out/AOL-simulator.html"
node research/aol/test_guides.mjs "$out/AOL-simulator.html"
python3 research/aol/motion/build.py "$out/Lane-tracking-lab.html" "$out/Motion-results.csv"
python3 research/aol/motion/controller_report.py "$out"
echo "Generated reports in $out"
