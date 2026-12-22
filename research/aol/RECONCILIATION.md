# Research brief: reconciling AOL with openpilot 1.0

Reviewed December 22, 2026. Status: source-level discovery complete; safety validation and release approval outstanding. No vehicle or firmware changes have been made.

## Product goal

A clean openpilot 1.0-based project with independently selected lane assistance and Hyundai Smart Cruise Control or manual speed. A separate parked preference for stock versus openpilot longitudinal control is desirable. Brake input continuing to work normally is essential, as is immediate and predictable driver takeover. The requested FrogPilot-like experience is a design hypothesis, not an approved actuation policy.

## Verified evidence

| Source snapshot | Version | Observation |
| --- | --- | --- |
| openpilot tag v1.0, 8773a6b3f7a92479638e2e97829a10d067f61e27 | 1.0 | Pins separate vehicle and safety dependencies, including opendbc at 66b4002800e30b0ca28f91f73e7dd872da147c76. |
| FrogPilot release, 2f6c13c6a4b94cedbb153bbb3ac57ab84c50fb4d (Oct 31, 2026) | 0.9.7 | Packaged release contains prebuilt firmware. This checkout alone does not establish its complete source-to-binary safety provenance. |
| FrogPilot-Testing, 2c26c8cacbc46a194c1cb65cd0a9b2ce5404935b (Dec 4, 2026) | 0.10.3 | Not yet based on openpilot 1.0. |
| FrogPilot contributor source, f745127be11e43950061b58eb00049598ff6a96e (Dec 17, 2026) | 0.10.3 | Contains a dedicated AOL application module and tests, and AOL-related references within safety source and tests, including Hyundai-specific coverage. |

A static inspection of the contributor source identified 39 declared AOL test methods and 124 assertion expressions/calls in its dedicated test module. Test names cover cruise/button behavior, startup/re-engagement, driver readiness, fault handling, steering/override-related conditions and pedal-related behavior. An additional six test methods in a common safety test module explicitly refer to AOL by name. These are source-level observations, not executed test results or evidence that all cases pass.

A keyword scan found AOL references in four common or vehicle-specific safety C/header files and 11 safety Python test/helper files of the contributor source, compared with zero explicit AOL references in those categories in the pinned v1.0 upstream dependency. This establishes that the contributor implementation involves the safety layer as well as application behavior. It does not identify a sufficient or approved set of changes, establish equivalence to the packaged release, or establish compliance.

FrogPilot's October 31 notes describe driver-distraction-related suspension, explicit steering selections on supported Hyundai vehicles, and changes to startup behavior to avoid unexpected steering activation. Its December 17 announcement says the 1.0 rebuild is still underway. These are maintainer statements, not an independent safety audit.

## Required evidence before road-ready development

1. Obtain the maintainer's source-to-firmware provenance, exact safety policy and recorded test evidence for the relevant release. Do not assume a contribution branch equals a released binary.
2. Have a qualified automotive safety reviewer assess the proposed separation of steering and speed intent against openpilot's immediate takeover requirements. Preserve all driver monitoring and actuator limits. Obtain an acceptable, documented safety case; neither popularity nor a passing unit test establishes compliance.
3. Verify the specific Palisade configuration, supported harness, existing OEM steering-assist and stock cruise status using documentation and non-actuating observations. Comma lists the 2020–22 Palisade as supported, but this is not certification of a custom AOL implementation.
4. Require the full pinned upstream safety suite and any additional approved feature coverage. Record exact source revisions, test environment, results, failure handling and independent review. Tests must cover clear driver takeover, no unexpected steering after startup or faults, misleading indicators, loss of communication, stock cruise cancellation, and selection changes only when safely disengaged.
5. Keep development isolated in offline replay and simulation, and leave actual vehicle acceptance and formal hardware/closed-course validation to qualified automotive specialists. Do not deploy a research branch to a road vehicle.

## Decision gates

- Product intent is defined and prior offline display-only simulation is tested.
- Source-level reference is found, and there is evidence of dedicated tests.
- Exact published firmware/safety source mapping, complete test results, independent safety review and v1.0 compatibility remain unverified.
- No go for live steering changes until those gates are resolved. No bypass implementation or installation is included in this repository.

## Primary references

- [FrogPilot project](https://github.com/FrogAi/FrogPilot)
- [FrogPilot October 31 update](https://frogpilot.com/blog/october-31st-2026-update/)
- [FrogPilot 1.0 roadmap](https://frogpilot.com/blog/the-future-of-frogpilot/)
- [December 17 release announcement](https://frogpilot.com/blog/openpilot-1-0-for-humans/)
- [openpilot safety requirements](https://docs.comma.ai/concepts/safety/)
- [openpilot supported cars](https://docs.comma.ai/CARS/)

The prior intent_preview.py remains an offline UI study; it is not a steering controller, evidence of hardware safety, or an AOL implementation.


## Follow-up: public test evidence and reproducibility (December 22)

The [public FrogPilot test workflow](https://github.com/FrogAi/FrogPilot/actions/workflows/tests.yaml) is marked disabled. Its latest visible test workflow run is dated November 1 and reports failure. The [run summary](https://github.com/FrogAi/FrogPilot/actions/runs/41360569066) attributes the failure to an approval expiring, not a demonstrated failing safety assertion. A December 17 [successful contributor branch update](https://github.com/FrogAi/FrogPilot/actions/runs/50000188367) is a branch-update workflow, not proof of passing application or vehicle safety tests. We did not find verified full-suite results for the exact source snapshots above. Other private or offline testing could exist; lack of public records is not proof that the software is unsafe.

The available local Mac has Python 3.9.6, whereas the pinned upstream v1.0 requires Python 3.12.13. The local runtime lacks pytest, NumPy, Cap'n Proto bindings, CFFI, SCons and Docker. The published FrogPilot and upstream full suites were not executed in that environment; no new dependencies were installed. The earlier isolated preview tests were executed successfully, but do not address vehicle safety.

### Evidence request for the maintainers (not sent)

Could you share the release-to-source and firmware provenance for Always On Lateral on supported Hyundai vehicles, the applicable safety requirements/review, the complete recorded application and vehicle safety test results for that release, and whether equivalent coverage is planned for the openpilot 1.0 rebuild? We are evaluating the design for an independent offline research project and want to understand the validation evidence before any implementation or vehicle integration.

### Next gate

Collect maintainer evidence, then arrange an isolated, reproducible test environment matching the pinned software with a qualified automotive safety reviewer. Do not infer a passing test suite from compilation, branch updates, test files being present, or popularity. No road-ready change has been approved.
