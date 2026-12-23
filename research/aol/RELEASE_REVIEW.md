# Palisade release review

**Status — offline evaluation only.** The preview and speed setting are separate branches. Neither is a combined driving build. No installation or vehicle trial is proposed.

## What the combined tests establish

| Question | Result in the simulated sessions |
|---|---|
| Can a parked preference change start driving control by itself? | Both flags stay off at startup and with MAIN alone. Changing the stored choice leaves the existing configuration intact until the test rebuilds it. |
| Does the selected mode persist? | Confirming selects openpilot in the next simulated session. Switching back restores Hyundai. CANCEL preserves the parked preference. |
| What if confirmation is dismissed or circumstances change? | Dismissal, going onroad, engagement or losing vehicle identity during confirmation leaves factory control selected in the default fixture. |
| What happens on a release build? | The panel hides the alpha choice and clears a prior alpha preference. A simulated reload uses Hyundai. |
| Can releasing CANCEL restart control? | Neither mode restarts during 100 subsequent input updates with SCC off and no new enable event. |
| What if inputs arrive together? | Both flags are off after CANCEL with SCC off in 64 combinations of mode, wheel, gas, brake, permanent steering fault and CAN validity. Some cases also contain independent disengagement conditions. |
| What if SCC still shows engaged? | With the factory configuration, the stock lateral flag stays on while the SCC report remains on in tests lasting 1, 2, 10 and 100 updates. The display marks cancellation requested and flags the conflicting SCC report. The delays are generated examples. |
| What if SET or RESUME is pressed again before MAIN is cycled? | A fresh, permitted SCC engagement in factory mode or SET/RESUME release in openpilot mode can re-engage the stock flags while the preview selection stays off. Neither example results from CANCEL release alone. |

**Open design issue.** The display study requires a new MAIN cycle after CANCEL. The stock system accepts another speed engagement without that cycle. Any future display must distinguish the driver's selection, reported lateral activity and current speed owner, even when they disagree. A pending cancellation cannot be labeled as confirmed shutdown.

## Evidence needed before a release decision

| Area | Required evidence | Current status |
|---|---|---|
| Physical input mapping | Independently correlate MAIN, CANCEL, SET and RESUME with driver inputs and vehicle status for each speed controller, including startup, stale inputs and rapid repeats. | Partial factory MAIN observations only. No recorded CANCEL input in the extracted arrays. |
| Driver authority | Measure manual steering effort, pedal priority and disengagement timing on an isolated instrumented bench. Establish agreed limits before evaluating results. | Stock steering overlap observed. Physical behavior unknown. |
| Brake requirement | Independent review of the conflict between continued assistance while braking and the stock disengagement path. Preserve existing protections pending review. | Unresolved. The display study suspends on brake. |
| Ownership and alerts | Prove that only the intended controller manages speed. Confirm cancellation and fault alerts against actual status, release eligibility and emergency braking availability. | Synthetic configuration and event tests only. |
| Hardware faults | Exercise signal loss, watchdogs, power interruptions, driver monitoring, invalid steering feedback and recovery with isolated hardware. Require independent review of results. | No hardware evidence for custom behavior. |
| Recovery | Demonstrate restoration of the exact approved software and factory configuration, then verify identity, settings, diagnostics and absence of unexpected activation on the bench. | No recovery rehearsal. |

## Change and recovery plan

- Keep the official release, preview commit and speed commit separately identifiable. Record the firmware, harness, device version and configuration for each future bench candidate. The observed device release and repository base have different commit IDs.
- Recheck the base and pinned opendbc revision before updating either branch. Review every runtime file difference. A changed stock statement, missing dependency or changed UI contract requires review before accepting new test expectations.
- Run both offline suites, the stock safety suite, build and process replay on the exact proposed candidate. Existing green jobs on different revisions do not certify a combined build.
- Hold any candidate showing mismatched authority, missing alerts, unexpected activation, unexplained diagnostic changes or failed recovery. Keep the device out of vehicle service until independent verification of the restored baseline.
- Keep personal logs and hardware evidence private. Record aggregate results, build identifiers, open findings and reviewer decisions separately from raw data.

The [integration review](INTEGRATION.md) covers the original requirements and the observed factory transitions. These checks do not establish on-road safety.
