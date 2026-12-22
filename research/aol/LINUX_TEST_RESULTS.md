# Reproduced stock openpilot 1.0 baseline on Linux — December 22, 2026

GitHub Actions was enabled with owner approval. Automation is isolated in [stock-baseline-ci-v1.0](https://github.com/sortasmart/openpilot-custom/tree/stock-baseline-ci-v1.0), not the AOL research branch. The workflow explicitly checks out the official release commit 8773a6b3f7a92479638e2e97829a10d067f61e27 and verifies the pinned opendbc commit 66b4002800e30b0ca28f91f73e7dd872da147c76. The Ubuntu 24.04 runner is non-hardware, read-only with respect to the repository, with no device access or deployment step.

## Verified results from run 2

| Check | Executed | Passed | Skipped | Failed/errors | Result |
|---|---:|---:|---:|---:|---|
| Upstream safety suite with undefined-behavior sanitizer | 3982 | 3580 | 402 | 0 | PASS |
| Upstream safety suite with coverage instrumentation | 3982 | 3580 | 402 | 0 | PASS (repeat) |
| Required line and branch coverage thresholds | — | — | — | 0 | PASS: 100% line and branch gates |
| Stock driving-state and cruise-speed simulations | 24 | 18 | 6 | 0 | PASS |
| Stock following-distance and lead replay tests | 11 | 10 | 1 | 0 | PASS |
| Full process replay | — | — | — | — | In progress at time of this report |

The coverage report measured 1,912 branches and covered all 1,912 (100%). The original upstream 100% line and branch thresholds were enforced without lowering them, and the safety job completed successfully. The first safety pass reported Ran 3982 tests in 26.085s; OK (skipped=402). The state/cruise run reported Ran 24 tests in 0.735s; OK (skipped=6). Following-distance and lead replay reported Ran 11 tests in 6.874s; OK (skipped=1). The latter resolves the shared-memory environment error encountered during the initial Mac work.

## Evidence and caveats

- [Run 2 summary](https://github.com/sortasmart/openpilot-custom/actions/runs/51149432835)
- [Successful safety job and coverage output](https://github.com/sortasmart/openpilot-custom/actions/runs/51149432835/job/157965749726)
- [Driving-state, speed, and full process replay job](https://github.com/sortasmart/openpilot-custom/actions/runs/51149432835/job/157965750396)
- [Validation workflow](https://github.com/sortasmart/openpilot-custom/blob/stock-baseline-ci-v1.0/.github/workflows/stock-v1-baseline.yml)

Run 1 stopped at the checkout-integrity gate because the runner's generic Git LFS filter transformed five test fixtures. Run 2 configured the runner's local Git filter to compare the raw committed bytes before asset download, and verified the exact source and pinned submodules. No coverage thresholds or test assertions were weakened. The official stock LFS client was used for the later asset-download step. The successful safety job also verified that tracked source files were unchanged after the tests.

These results validate the unmodified stock release only; they do not approve or test a modified steering controller, are not hardware/closed-course testing, and are not an independent automotive safety review. The research preview is display-only. The requested continued steering during braking has not been implemented or installed.
