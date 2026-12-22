# Cruise intent & independent speed — offline research

Base: official openpilot v1.0 (`8773a6b3f7a92479638e2e97829a10d067f61e27`).
Target use case: 2022 Hyundai Palisade with stock Smart Cruise Control
and a comma three X. The intended button semantics are a hypothesis to
validate, not a claim of compatibility with any particular Palisade trim,
firmware, harness, or ECU configuration.

## Design target

The driver wants a MAIN switch for selecting lateral assistance and
independent speed selection: choose manual speed or let stock ACC maintain
a set speed using the car's usual SET/RESUME behavior. The desired selection
can remain visible across pedal use without falsely showing steering as active.

The following is a **display-only simulation**. MAIN ON means *request
selected*, not steering authorization. The OEM cruise engagement flag is
fictional input; no commands are emitted to engage or resume ACC.

| Scenario | Lateral request preview | Speed preview |
| --- | --- | --- |
| MAIN OFF | Off | Manual |
| MAIN ON, stock ACC not engaged | Requested | Manual |
| MAIN ON, stock ACC reports engagement | Requested | Stock ACC |
| Brake, accelerator, cancel or steering override | Suspended | Driver override |
| Override released while MAIN remains on | Still suspended | Reported speed mode |
| Lost input, fault, or driver not ready | Unavailable | Unknown |
| Explicit MAIN off then on, valid sample without override | Requested | Reported speed mode |

MAIN off/on clears the mock suspension only; this is intentionally not a
real vehicle re-engagement procedure. The fixture's separate parked study
setting lets users compare stock and openpilot longitudinal preferences
without changing the actual longitudinal controller.

## Safety and architecture

openpilot's v1.0 [safety requirements](../../docs/concepts/safety.md)
require immediate driver takeover through brake or cancel and preserve
actuator limits and driver monitoring. The desired continuous live steering
during brake application is **not** implemented here. Treating a preference
as authorization or automatically recovering after an override could
contradict the safety contract.

At v1.0, vehicle integration, driving-state logic, controls, and UI are
separate parts of the project. Platform-specific behavior and safety rules
are in pinned submodules including opendbc and panda. Keep the independent
intent study outside those runtime components; do not change any of them
or connect this preview to a real car.

## Run and evaluate

From repository root, using Python 3.9+ (no additional dependencies):

```sh
python3 research/aol/intent_preview.py
```

Tests cover independent stock ACC reporting, manual speed, override and
fault precedence, no automatic mock rearm, parked-only preference changes,
and an exhaustive binary-input sweep. These tests validate the
preview's UI semantics only; they are not vehicle safety certification,
actual Hyundai signal validation or a road-readiness test.

Next: collect non-actuating, anonymized observations of OEM cruise and
lane-assistance status, verify exact hardware/firmware configuration and
compare the study assumptions with upstream documentation. Use only
offline replay and simulator environments for any experimental work.
