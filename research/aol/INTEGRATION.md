# Palisade lateral assistance integration review

**Decision for this branch — keep the feature in simulation.** The stock system does not provide the two defining behaviors of the proposed experience. Selecting MAIN alone does not start steering assistance, and moving brake presses end engagement. The preview shows a selection, never proof of steering authority.

## Behavior by driver action

| Action | Desired experience | Stock v1.0 in the offline bench | Remaining decision or evidence |
|---|---|---|---|
| MAIN on, manual speed | Select lateral assistance without starting speed control | Both control flags remain off | Establish a reliable selection signal in each mode and how the driver knows when help is active |
| Set speed | Use the chosen speed controller | Factory mode follows a permitted SCC engagement edge. In openpilot mode releasing SET or RESUME enables both flags | Verify physical buttons and mode indication separately for each configuration |
| Steer by hand | Allow immediate manual input | Ordinary wheel input leaves the lateral flag on. An explicit steering disengagement ends engagement | Quantify override effort and response independently |
| Press accelerator | Keep lateral assistance during normal acceleration | With accelerator disengagement off, lateral stays on and the openpilot speed flag drops during override. With it on, engagement ends | Preserve the existing disengagement preference |
| Press brake while moving | Continue lateral help during ordinary braking | Brake ends engagement even with wheel and accelerator input | Unresolved conflict with the existing disengagement path. No approved definition of ordinary braking |
| CANCEL | End both lateral assistance and speed control, even with MAIN still on | Factory mode follows SCC going off. Openpilot mode responds to CANCEL itself | Preview clears selection immediately and flags any continuing SCC report. Verify actual shutdown timing in each mode |
| MAIN off | End lateral assistance | Loss of availability disables both flags. A MAIN button event alone can leave both on in the openpilot fixture | Do not use availability as a universal MAIN indicator |
| Invalid data or steering fault | Clear indication when assistance is unavailable | Invalid CAN or permanent steering fault disables both. A short temporary fault can suppress lateral while the system remains active | Check actual alert timing, recovery, driver monitoring and fault priority |

### Design boundaries

1. Keep the parked speed preference separate from the driver's per-drive selection. Changing the preference must never request movement. The separate settings branch retains the stock alpha warning and release restriction.
2. Distinguish requested assistance, current control status and speed ownership. The preview is a display study only. It suspends after braking. CANCEL clears the selection entirely. Releasing CANCEL leaves both requests off. The preview assumes a clean MAIN off/on cycle for fresh lateral selection, with speed engagement separate. This is a study assumption and leaves the braking requirement open.
3. Evaluate MAIN independently in both modes. The [pinned Hyundai reader](https://github.com/commaai/opendbc/blob/66b4002800e30b0ca28f91f73e7dd872da147c76/opendbc/car/hyundai/carstate.py#L119-L131) uses the factory cruise main state in SCC mode and a different availability signal in openpilot mode. A simulated button press with availability held true tests this distinction. Actual behavior in openpilot speed mode remains unknown.
4. Preserve stock disengagement and driver monitoring while evaluating the proposal. [Comma's safety guidance](https://docs.comma.ai/concepts/safety/) describes the driver's ability to override by steering, accelerating or braking. Steering overlap alone cannot demonstrate that all override paths work.

## Recorded transitions with factory SCC

The local comparison examined 203 eligible segments. Counts refer to changes in reported state while moving above 2 m/s. Columns show lateral status just before the change and about 100 milliseconds later. Different rows can describe the same maneuver.

| Change | Observed | Matched | Off to off | Off to on | On to off | On to on |
|---|---:|---:|---:|---:|---:|---:|
| MAIN available | 16 | 16 | 16 | 0 | 0 | 0 |
| MAIN unavailable | 6 | 6 | 5 | 0 | 1 | 0 |
| SCC engaged | 52 | 52 | 0 | 52 | 0 | 0 |
| SCC disengaged | 54 | 54 | 53 | 0 | 1 | 0 |
| Brake pressed | 279 | 277 | 225 | 0 | 52 | 0 |
| Accelerator pressed | 348 | 348 | 326 | 0 | 0 | 22 |

All 22 accelerator windows starting active stayed active throughout. The brake was pressed at 52 of 54 SCC disengagements. The saved signals cannot identify CANCEL presses. Two valid frames showed MAIN unavailable while SCC still reported engaged. An automated test covers two such frames followed by both off.

The scorer requires consecutive valid car states with valid CAN, a gap of at most 25 ms and no segment crossing. It uses the last control report strictly before the transition and the first at or after 100 ms, allowing up to 25 ms of endpoint lag. It rejects invalid control reports or gaps over 25 ms across the window. Two brake transitions lacked usable windows. Counts do not establish causality, true actuator timing or driving performance.

## Test scope and reproduction

Run `bash research/aol/run_offline.sh` with the dependencies in the [research README](README.md). To recompute local aggregates, use `python3 research/aol/motion/transition_counts.py ../private-series` after [signal extraction](motion/REPLAY.md). CI uses synthetic inputs exclusively.

The integration bench runs the pinned Hyundai button logic, CarEvents, Events and StateMachine. It executes selected v1.0 statements for pedal events, invalid CAN and control flags directly from the source in an isolated Python process. Two placeholder modules stand in for messaging type annotations and a calibration constant used in alert text. Vehicle state is synthetic, the fingerprint and firmware lists are empty, and no alert is rendered. The tests cover neither the full driving process nor any actuator. Passing confirms the expected stock behavior, including known differences from the product goal.

## Before any vehicle trial

| Independent review | Evidence still required |
|---|---|
| Vehicle configuration | Exact firmware and harness compatibility, button identity in each mode, power cycles, stale signals and contradictory indicators |
| Driver authority | Instrumented steering effort and response, pedal and CANCEL behavior, immediate disengagement and absence of unintended re-engagement |
| Speed ownership | Demonstrate a single speed controller at a time, no acceleration on selection, and document effects on factory emergency braking |
| Fault handling | Hardware-in-the-loop evidence for communication loss, steering faults, watchdogs, driver monitoring and recovery. Verify driver alerts against actual state |
| Release decision | Independent automotive safety review of the braking requirement, agreed acceptance criteria, then controlled closed-course validation by qualified personnel |

No runtime change, firmware change or installation is part of this review.
