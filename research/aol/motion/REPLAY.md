# Recorded-input controller replay

This offline comparison uses openpilot v1.0 with its pinned opendbc dependency and Python 3.12. Use a trusted local tar stream of full-rate rlog.zst files with the normal route directory names. Run from the repository root with the controller bench dependencies installed. Keep the working folder private.

```sh
export PYTHONPATH="$PWD:$PWD/opendbc_repo"
python3 -B research/aol/motion/extract_signals.py ../private-series < segments.tar
python3 -B research/aol/motion/check_replay.py
python3 -B research/aol/motion/replay_metrics.py ../private-series ../results.csv
```

The extractor reads segments in memory, uses relative millisecond timestamps and saves numeric arrays to a fresh local directory. No video, VIN, GPS or driver image is included. The arrays still describe individual driving behavior. Do not commit them. Only the aggregate CSV is intended for review.

### Test boundary

The stock torque controller consumes the recorded active state and already limited desired curvature. It uses reported speed, steering angle, driver steering input, vehicle parameters, lateral delay and valid live torque parameters when available. Its feedback check compares the replayed request with the latest interface report. The controller does not read the recorded request as an answer. Inputs use latest prior timestamps. Exact process scheduling is unavailable. The last sensor sample carries across adjacent segments with an estimated 10 ms boundary interval. Controller history restarts at a drive boundary or segment gap.

Scoring excludes the first second and final 20 ms of each segment, stale or invalid required messages, ambiguous repeated command matches, and inconsistent activation or curvature. The target is the first carControl within 5 ms following controlsState. Invalid live tuning leaves the previous tuning in place. Aggregate errors use absolute differences on the normalized steering request scale. The 0.01 and 0.05 bins are descriptive, not pass criteria. Subgroups overlap.

The separate downstream check compares recorded requests with the second following carOutput message subject to cadence checks. The vehicle interface publishes its previous output before processing the next command. This time association is an estimate. It measures differences between software stages, not measured force, wheel response, or a hardware test. No controller command is sent, and neither engagement logic nor counterfactual behavior is validated.

## Palisade findings

Of 208 full-rate segments, 203 met the configuration and signal requirements. Of 1,179,744 controller frames, 1,158,567 met the scoring criteria. The 492,356 scored active frames include 8,969 with driver steering input and 13,243 with accelerator input. None showed braking or inactive Smart Cruise Control (SCC). All 308,412 scored frames above 2 m/s with cruise available and SCC disengaged showed inactive lateral control and zero steering requests.

The replay was within 0.01 of the recorded normalized steering request on 491,922 active frames (99.91%). Reading inputs one millisecond earlier reduced the number of differences over 0.01 from 434 to 273. To reproduce that sensitivity check, append `1` to the metrics command and use a different CSV filename.

The downstream comparison matched 491,946 active frames. All 107 differences of 0.90 or more occurred during driver steering input. In 66 of these frames the interface reported zero output. Timing and downstream command processing can both affect this comparison.

These are correlated samples, not independent takeover events. The findings show that driver steering can coincide with active assistance. They cannot establish takeover effort or validate continued assistance during braking or manual speed control. GitHub runs the synthetic checks only.
