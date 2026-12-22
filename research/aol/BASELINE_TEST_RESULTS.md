# Stock openpilot 1.0 baseline validation — December 22, 2026

**Scope:** offline tests only. No vehicle connection, changes to vehicle software or safety firmware, or deployment. This is a test-environment baseline, not a safety case for Always On Lateral.

## Revisions and environment

- Official openpilot v1.0: 8773a6b3f7a92479638e2e97829a10d067f61e27.
- Research branch tested: 98a05ada3eaa811b4d258c969229b7985be14f90.
- Pinned opendbc: 66b4002800e30b0ca28f91f73e7dd872da147c76; all six upstream submodules checked out at their pinned revisions.
- macOS arm64, Apple LLVM 21.0.0, CPython 3.12.13, uv 0.14.0. Python, dependencies and build products are isolated in a temporary local folder. The root openpilot and separate opendbc testing environments were installed using their frozen lockfiles. No global Python or system settings were changed.
- Native targets for common, cereal, msgq and the longitudinal solver built successfully. The stock code and pinned submodules were unchanged.

## Observed results

| Test group | Executed | Passed | Skipped | Failed/errors | Result |
|---|---:|---:|---:|---:|---|
| Stock opendbc safety, undefined-behavior sanitizer | 3982 | 3580 | 402 | 0 | PASS |
| Same safety suite with coverage instrumentation | 3982 | 3580 | 402 | 0 | PASS (repeat, not distinct tests) |
| Stock driving-state tests | 7 | 7 | 0 | 0 | PASS |
| Stock cruise-speed simulations | 17 | 11 | 6 | 0 | PASS |
| Stock following-distance and lead tests | 11 | 9 | 1 | 1 | INCOMPLETE: replay environment error |
| Offline research preview and acceptance tests | 22 | 22 | 0 | 0 | PASS |

The safety suite output was Ran 3982 tests in 16.694s; OK (skipped=402). The coverage-instrumented rerun was Ran 3982 tests in 12.007s; OK (skipped=402). Counts exclude skipped tests from passes. The repeated safety suite does not constitute additional unique passing tests.

The coverage reporting step failed because gcovr found no usable coverage data. No line or branch coverage percentage can be claimed. The lead/radar replay test encountered a shared-memory permission error followed by a cleanup error in this execution environment; not a verified pass or evidence of a defect in the steering or braking algorithms. The upstream end-to-end simulator test is disabled in the stock workflow and its driving test is explicitly skipped in source. Full process replay, model-data download/build and end-to-end simulation are not verified here.

## Reproduction outline

Use a disposable checkout of the pinned release or research branch. Install Python 3.12.13 and use separate virtual environments for the root project and the pinned opendbc submodule. Initialize all submodules at their locked revisions. In the opendbc checkout, use the pinned dependency lockfile (uv sync --frozen --extra testing --no-default-groups). With its environment activated and PYTHONPATH set to the opendbc checkout, run from opendbc/safety/tests:

    SAFETY_COVERAGE=0 python -m unittest discover -s .
    SAFETY_COVERAGE=1 python -m unittest discover -s .

Run the upstream gcovr coverage gate in a compatible isolated Linux environment, not a weakened substitute. The root openpilot environment was installed with uv sync --frozen --all-extras. In that environment, from the openpilot root, the targeted native builds were:

    scons -u --cache-disable -j4 openpilot/common openpilot/cereal msgq_repo
    scons -u --cache-disable -j4 openpilot/selfdrive/controls/lib/longitudinal_mpc_lib

Then use the stock test modules with PYTHONPATH including the root and msgq submodule, in an isolated non-hardware environment:

    python -m unittest openpilot.selfdrive.selfdrived.tests.test_state_machine
    python -m unittest openpilot.selfdrive.car.tests.test_cruise_speed
    python -m unittest openpilot.selfdrive.controls.tests.test_following_distance openpilot.selfdrive.controls.tests.test_leads
    python -B research/aol/intent_preview.py
    python -B research/aol/test_acceptance.py

## Next validation gate

Reproduce the stock safety coverage gate and process replay in a compatible isolated Linux test environment; obtain an independent automotive safety review and release-to-source evidence for the proposed design. GitHub Actions was disabled on this fork and was not enabled during this work. Do not treat the stock baseline or the display-only prototype tests as validation of a modified vehicle controller. The requested live steering during braking has not been implemented, evaluated, or installed.
