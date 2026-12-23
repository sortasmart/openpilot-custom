#!/usr/bin/env bash
# Read only three pinned files from the speed branch. Never check out or merge it.
set -euo pipefail
cd "$(dirname "$0")/../.."
speed=5b11a46efd3d83ecba890a97c756aec0edd6d41d
base=8773a6b3f7a92479638e2e97829a10d067f61e27
dbc=66b4002800e30b0ca28f91f73e7dd872da147c76
panel=openpilot/selfdrive/ui/layouts/settings/developer.py
git merge-base --is-ancestor "$base" "$speed"
test "$(git rev-parse "$speed:opendbc_repo")" = "$dbc"
test "$(git -C opendbc_repo rev-parse HEAD)" = "$dbc"
git diff --exit-code "$base" "$speed" -- . ":(exclude)$panel" ':(exclude)tools/sortasmart/**' ':(exclude).github/workflows/palisade-speed.yml'
git diff --exit-code "$base" -- . ':(exclude)research/aol/**' ':(exclude).github/workflows/palisade-preview.yml'
tmp=$(mktemp -d)
git archive "$speed" "$panel" tools/sortasmart/test_speed_setting.py tools/sortasmart/test_speed_integration.py | tar -xf - -C "$tmp"
export PYTHONPATH="$PWD:$PWD/opendbc_repo:$tmp/tools/sortasmart"
export PYTHONDONTWRITEBYTECODE=1
python3 "$tmp/tools/sortasmart/test_speed_setting.py"
python3 "$tmp/tools/sortasmart/test_speed_integration.py"
python3 research/aol/check_combined.py -v
