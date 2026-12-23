# Palisade integration candidate

This branch combines the parked speed setting with read-only diagnostics and regression tests. It does not activate Always On Lateral. The only intentional runtime difference from v1.0 is the Developer settings panel. The alpha warning, vehicle eligibility check, and release-build restriction remain. The stored choice is read during configuration. A selection alone must never engage the car.

## Reproduce the checks

Use a full Git history containing the pinned preview and speed commits. Initialize the pinned opendbc submodule. With the project Python dependencies and Node installed, run from the repository root.

```sh
bash tools/sortasmart/check_integration.sh
```

The test harness extracts the pinned research code into a temporary directory and reads stock control logic from this checkout. It uses mock UI and parameter services. Use the pinned opendbc testing environment for the stock C safety harness.

```sh
PYTHONPATH="$PWD/opendbc_repo" python -B tools/sortasmart/check_safety_contract.py -v
```

The Hyundai cases verify that MAIN alone grants no permission with factory SCC off, SCC exit removes permission, releasing the brake does not restore permission, and the openpilot speed fixture exits on CANCEL. These checks run in a test process without hardware. They do not establish support for a particular device firmware.

## Private audit

For trusted local archives of full-rate logs, the optional read-only command emits aggregate counts. Store the archive and report outside this repository.

```sh
PYTHONPATH="$PWD:$PWD/opendbc_repo" python -B tools/sortasmart/aol_audit.py < ../segments.tar > ../permission-summary.json
```

Each observation is a valid safety report with exactly one matching Hyundai board and valid receive checks. It must have valid car state and control reports from the preceding 25 ms. The preceding half-second of vehicle states must have gaps no greater than 25 ms, speed above 2 m/s and constant MAIN, SCC and brake status. Windows cannot cross segment boundaries. Only segments reporting the Palisade with factory speed control qualify.

For disagreements only, a separate diagnostic checks whether SCC changes in the next 100 ms. It does not modify the original observation. Short windows and invalid future data are reported separately.

Missing groups have no qualifying observations. A missing permission or lateral count in a populated group means zero. Counts overlap in time. The safety permission flag can differ from a steering request. Neither establishes actual steering force. Invalid reports, unmatched reports, short history, and unstable or slow samples are counted separately.

## Release decision

Do not promote this candidate as an AOL build. The [stock safety code](https://github.com/commaai/opendbc/blob/66b4002800e30b0ca28f91f73e7dd872da147c76/opendbc/safety/safety.h#L310-L323) exits controls on braking and the [factory Hyundai safety policy](https://github.com/commaai/opendbc/blob/66b4002800e30b0ca28f91f73e7dd872da147c76/opendbc/safety/modes/hyundai_common.h#L46-L60) removes permission when SCC is off. The offline preview's MAIN-cycle assumption after CANCEL can disagree with stock engagement. See the [review](https://github.com/sortasmart/openpilot-custom/blob/7c4306ea5a89d6251f833ceda369d36bd618e844/research/aol/RELEASE_REVIEW.md) for required independent verification.
