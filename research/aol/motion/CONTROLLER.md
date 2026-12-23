# Palisade controller bench

The experiment imports stock openpilot v1.0 (8773a6b) and opendbc (66b4002) from the checkout. It never invokes a vehicle controller, Panda, CAN bus, device services or an engagement manager. It runs the lateral torque calculation with synthetic measurements, a 10 ms timestep and default Palisade parameters. No vehicle data is required.

## Reproduce locally

In the v1.0 checkout with the pinned opendbc submodule and Python 3.12 environment, use an output directory outside the repository.

```sh
export PYTHONPATH="$PWD:$PWD/opendbc_repo"
python3 -B research/aol/motion/check_controller.py
python3 -B research/aol/motion/controller_report.py ..
```

The bench uses numpy, pycapnp, pycryptodome, tqdm, setproctitle and zstandard. The HTML is standalone after generation.

## What changes between runs

The original lab uses idealized steering with no stock curvature limit. The limited reference adds the stock curvature helper. The torque comparison adds the unmodified LatControlTorque calculation, the Hyundai conversion functions, and VehicleModel to synthesize steering feedback. The controller uses a fixed delay estimate based on the default steering actuator delay. The steering response time is swept independently. The simulation omits real tire forces, steering friction dynamics, camera input, live tuning and downstream safety or actuator behavior.

The synthetic path tracker is identical in form across runs. Its inputs evolve with each path, so its requests can differ. The limited reference differs slightly from the earlier lab even at low speed because the stock curvature helper also limits the initial rate of change. The acceleration bound and rate of change are distinct.

The bend scenario keeps tracking requested throughout. A scripted steering override gives priority to the driver model while the controller still computes. The accelerator scenario increases speed with tracking requested. Brake, cruise exit and fault scenarios supply an inactive flag at four seconds. These last two scenarios share a schedule by design. The experiment checks the response to the flag, not whether openpilot would issue it. A driver model starts one second after the flag and the wheel relaxes during the gap. The bench does not test autonomous reactivation, continued steering through braking, or the real driver experience.

## Reading the CSV

The 108 rows cover six scenarios, three speeds, three response assumptions and two main models. The original lab is an additional chart overlay at 0.16 seconds. Times are seconds since simulation start. Each trace stops at its first ±0.80 m reference crossing for reporting. Blank crossing times mean no crossing. Peak offsets are absolute and withheld for incomplete runs. The four-second marker alone has no effect during continuous tracking.

The acceleration error is root mean square in m/s² between the limited request and synthetic measured acceleration during assisted samples without driver intervention, before any cutoff. It includes timing lag. The near-limit duration counts absolute normalized torque output of at least 0.999. It is blank for the reference. Curvature bound duration counts the stock helper’s acceleration or absolute curvature flag, which excludes rate limiting. Neither count is a hardware limit measurement. The 72 mph cases end before the scripted event, so repeated initial paths are not independent takeover trials.
