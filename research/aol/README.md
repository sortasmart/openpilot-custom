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
| MAIN OFF, stock ACC disengaged, no override | Off | Manual |
| MAIN OFF, stock ACC still reports engagement | Off | Unknown |
| MAIN ON, stock ACC not engaged | Requested | Manual |
| MAIN ON, stock ACC reports engagement | Requested | Stock ACC |
| Ordinary wheel input with MAIN on | Existing request unchanged | Reported speed mode |
| Accelerator with disengagement preference off | Existing request unchanged | Driver override |
| CANCEL pressed or released while MAIN stays on | Off, selection cleared | Manual if SCC reports off, otherwise flag continuing SCC |
| Brake, explicit steering disengagement or accelerator with preference on | Suspended with MAIN on | Driver override |
| Brake or explicit disengagement released while MAIN remains on | Still suspended | Reported speed mode |
| Lost input, fault, or driver not ready | Unavailable | Unknown |
| Explicit MAIN off then on, valid sample without override | Requested | Reported speed mode |

CANCEL requests shutdown of both lateral assistance and speed control for either speed preference. Button release alone never reselects assistance. The preview keeps the parked preference unchanged. The preview requires a clean MAIN off/on cycle for a fresh lateral selection. A new SET or RESUME alone leaves the preview deselected. Stock engagement can disagree with that selection. Guide 12 illustrates this distinction.

The [2022 Palisade owner’s manual, pages 5-154 and 5-155](https://www.carmanualsonline.info/hyundai-palisade-2022-owners-manual/49) distinguishes temporary cancellation from switching cruise off. Treat MAIN and CANCEL as separate inputs.

Only a valid, fault-free MAIN off sample with the driver ready, ACC disengaged and no override clears the mock suspension. A conflicting report keeps it latched even if MAIN immediately returns. This affects the display only and this is intentionally not a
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
python3 -B research/aol/intent_preview.py
python3 -B research/aol/test_acceptance.py
```

Tests cover independent stock ACC reporting, manual speed, override and
fault precedence, no automatic mock rearm, parked-only preference changes,
and an exhaustive binary-input sweep. These tests validate the
preview's UI semantics only; they are not vehicle safety certification,
actual Hyundai signal validation or a road-readiness test.

The Palisade study reproduced a two-sample disagreement between cruise
availability and engagement when MAIN turned off. The acceptance suite
models this sequence with synthetic inputs. Raw logs stay outside this tree.
The speed preference never changes what the simulated factory cruise reports.

## Interactive display simulator

Run from the repository root. Choose a destination outside the checkout for
the generated standalone HTML file so the isolation checks remain meaningful.

```sh
python3 -B research/aol/build_simulator.py ../AOL-simulator.html
python3 -B -m unittest discover -s research/aol
```

Open the HTML in a browser. Next step advances the guide. Switches create a
custom sample and Reset restarts the selected guide. The table covers 2,048
combinations of input flags for each of three histories (ready, suspended, canceled). The browser
shows an unknown selection when input is invalid. Scenario 4 reconstructs
the observed signal sequence without embedding raw driving data. Other
scenarios are illustrative. The exercise does not simulate vehicle motion.

The twelve guides pair editorial product expectations with the revised
display model. Custom sequences intentionally have no predetermined goal.
The simulator opens on the manual-speed example. The summary chart uses only
aggregate observations above 2 m/s with cruise available. No raw route
data is included. Run the additional guide tests with Node 18 or newer
after generating the HTML.

```sh
node research/aol/test_guides.mjs ../AOL-simulator.html
```

## Recorded pedal study

Run `python3 -B research/aol/pedal_study.py < flags.jsonl` for a 50 ms
pairing tolerance or pass 25 as the first argument for a sensitivity check.
Each input line is one prefiltered factory-cruise Palisade segment, encoded
as a JSON array of two timestamp-ordered lists. The first contains rows
[relative milliseconds, valid and CAN valid, MAIN available, SCC engaged,
speed above 2 m/s, brake, gas]. The second contains rows [relative
milliseconds, latActive or null for invalid]. Both use the same time origin.
No driving logs or vehicle identifiers are stored in this branch.

The displayed observations describe historical 10 Hz software reports.
The guides keep those observations separate from both the product goal
and the synthetic preview. They do not infer delivered steering torque.

The steering input switch represents ordinary wheel input. Explicit steering
disengagement is a separate synthetic condition. The accelerator preference
defaults off and is a per-sample study input, not a persistent vehicle setting.
This preview models sustained inputs and does not replicate stock edge timing.
No status in this guide establishes that torque is being applied.

## Manual speed and cruise transitions

Run `python3 -B research/aol/manual_speed_study.py < flags.jsonl` with the
same filtered input format as the pedal study. The optional first argument
sets the maximum pairing difference in milliseconds. Windows use 11
consecutive matched observations centered on the first changed status,
with 35 ms tolerance around the nominal 100 ms sampling grid. They require
valid data above 2 m/s throughout. The stable counts describe overlapping
windows. The SCC-off study separately counts windows containing braking.
The prior-only comparison uses the latest report no later than the state
within the tolerance. It is a sensitivity check, not a measure of causality.

## Offline motion comparison

From this directory run the following with Python 3.9 or newer.

```sh
python3 -B motion/build.py ../../../Lane-tracking-lab.html ../../../Motion-results.csv
python3 -B -m unittest motion.test_motion
```

The two synthetic models compare requiring cruise with allowing an independent
request. They share a road and a scripted speed profile, and neither imports
the preview, openpilot or a vehicle interface. Driver override is assumed to
have priority. Brake, Cancel, MAIN off, loss of lane signal and simulated
driver unavailability terminate the assisted part of each run. The latter
cases intentionally share a handover model. Only the brake case changes
speed during that handover.

The 324 rows include repeated trajectories when a selected delay or wheel
assumption does not apply. They are a parameter sweep, not independent
observations. Crossing times are seconds since the run began, blank if the
reference is never reached after 4 s. The reference is a geometric illustration,
not a safety limit. Numeric convergence checks establish consistency of the
integrator only. The study cannot validate a driver response, steering torque,
a real fault detector, a cruise implementation or vehicle safety.

## Full-rate Palisade replay and automated checks

See the [recorded-input method and aggregate findings](motion/REPLAY.md).
Run `bash research/aol/run_offline.sh` from the repository root with Node,
Python 3.12, the pinned opendbc submodule and the packages listed in the
[preview workflow](../../.github/workflows/palisade-preview.yml). The suite
uses synthetic inputs. Private driving records stay outside the checkout.
The branch adds research files and one workflow. All original release files
must remain unchanged.

See the [integration review](INTEGRATION.md) for the stock behavior tests, recorded transitions and remaining hardware questions.

## Combined checks across branches

Run `bash research/aol/run_combined.sh` after the offline suite, using a checkout containing the [speed setting revision](https://github.com/sortasmart/openpilot-custom/commit/5b11a46efd3d83ecba890a97c756aec0edd6d41d). The script reads the panel and two tests from that immutable Git revision into a temporary directory. It leaves the working tree and both branches unchanged. The hosted job fetches full history. A shallow clone may need the speed branch and its v1.0 ancestor first.

The panel uses simulated parameter storage and GUI services. Each simulated restart rebuilds the pinned Hyundai configuration from the preference. A separate display study runs beside stock engagement logic. No device cycle, CAN traffic, actuator, safety firmware or physical handover is exercised. See the [release review](RELEASE_REVIEW.md).
