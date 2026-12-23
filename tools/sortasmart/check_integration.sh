#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
base=8773a6b3f7a92479638e2e97829a10d067f61e27
preview=7c4306ea5a89d6251f833ceda369d36bd618e844
speed=5b11a46efd3d83ecba890a97c756aec0edd6d41d
dbc=66b4002800e30b0ca28f91f73e7dd872da147c76
library=${1:-$PWD/opendbc_repo}
git merge-base --is-ancestor "$speed" HEAD
git merge-base --is-ancestor "$base" "$preview"
test "$(git -C "$library" rev-parse HEAD)" = "$dbc"
git -C "$library" diff --exit-code "$dbc" --
git diff --exit-code "$speed" -- . ':(exclude)tools/sortasmart/**' ':(exclude).github/workflows/palisade-speed.yml'
git diff --exit-code "$base" -- . ':(exclude)openpilot/selfdrive/ui/layouts/settings/developer.py' ':(exclude)tools/sortasmart/**' ':(exclude).github/workflows/palisade-speed.yml'
tmp=$(mktemp -d)
git archive "$preview" research/aol | tar -xf - -C "$tmp"
ln -s "$PWD/openpilot" "$tmp/openpilot"
suite="$tmp/research/aol"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD:$library:$PWD/tools/sortasmart:$suite:$suite/motion"
python -B tools/sortasmart/test_speed_setting.py
python -B tools/sortasmart/test_speed_integration.py
python -B tools/sortasmart/test_aol_audit.py
python -B "$suite/check_engagement.py"
python -B "$suite/check_combined.py"
python -B "$suite/build_simulator.py" "$tmp/AOL-simulator.html"
node "$suite/test_guides.mjs" "$tmp/AOL-simulator.html"
