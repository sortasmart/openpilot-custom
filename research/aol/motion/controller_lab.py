"""Isolated controller bench. Synthetic numbers in, aggregate measurements out."""
from dataclasses import dataclass
from math import sin, cos, tan, atan, degrees, exp, sqrt
from types import SimpleNamespace

from opendbc.car.hyundai.interface import CarInterface, CAR
from opendbc.car.vehicle_model import VehicleModel
from openpilot.selfdrive.controls.lib.drive_helpers import clip_curvature
from openpilot.selfdrive.controls.lib.latcontrol_torque import LatControlTorque

from model import bend, simulate, WHEELBASE, SPEEDS, EVENT, MARGIN

DT = 0.01
SCENES = ('bend', 'steer', 'gas', 'brake', 'drop', 'fault')
TAUS = (0.10, 0.16, 0.24)


@dataclass(frozen=True)
class Frame:
    time: float
    offset: float
    requested: float
    measured: float
    enabled: bool
    driver: bool
    effort: float
    limited: bool
    integral: float


def run(scene, mph, tau=0.16, reference=False):
    if scene not in SCENES or mph not in SPEEDS or tau not in TAUS:
        raise ValueError('Unknown experiment')
    cp = CarInterface.get_non_essential_params(CAR.HYUNDAI_PALISADE).as_reader()
    if cp.lateralTuning.which() != 'torque' or cp.steerControlType != 'torque':
        raise ValueError('Unexpected controller selection')
    vm = VehicleModel(cp)
    ci = CarInterface(cp)
    control = LatControlTorque(cp, ci, DT)
    params = SimpleNamespace(roll=0., angleOffsetDeg=0.)
    # The independent cruise-drop trace supplies a continuous enabled schedule
    # for the uninterrupted bend. The experiment never sends an engagement event.
    schedule = simulate('drop' if scene == 'bend' else scene, mph, independent=scene == 'bend')
    distance, offset, heading, wheel, request = 0., 0.25, 0., 0., 0.
    frames = []
    for p in schedule:
        v, active, driver = p.speed, p.assist, p.driver
        curve = bend(distance)
        measured = tan(wheel) / WHEELBASE
        # The stock interface represents positive road curvature with negative steering angle.
        angle = degrees(vm.get_steer_from_curvature(-measured, v, 0.))
        cs = SimpleNamespace(vEgo=v, steeringAngleDeg=angle, steeringPressed=driver)
        # The same synthetic lane tracker drives both branches. Neither uses a camera model.
        demand = curve - offset / (v * 0.48)**2 - 1.8 * heading / (v * 0.48)
        request, clipped = clip_curvature(v, request, demand if active else measured, 0.)
        if not active:
            control.reset()
        if reference:
            output, integral = 0., 0.
            equivalent = request
        else:
            output, _, log = control.update(active, cs, vm, params, False, request, clipped, float(cp.steerActuatorDelay))
            integral = control.pid.i
            if active and abs(log.actualLateralAccel - measured * v**2) > 1e-4:
                raise AssertionError('Vehicle model conversion mismatch')
            # Idealized linear response, no EPS, tire model, CAN or hardware.
            equivalent = ci.lateral_accel_from_torque()(-output, control.torque_params) / v**2
        frames.append(Frame(p.time, offset, request * v**2, measured * v**2, active, driver,
                            float(output), bool(clipped), float(integral)))
        if driver:
            equivalent = curve - (offset - p.target) / (v * 0.68)**2 - 1.8 * heading / (v * 0.68)
        elif not active:
            equivalent = 0.
        wheel += (atan(WHEELBASE * equivalent) - wheel) * (1 - exp(-DT / tau))
        progress = v * cos(heading) / (1 - curve * offset)
        distance += DT * progress
        offset += DT * v * sin(heading)
        heading += DT * (v * tan(wheel) / WHEELBASE - curve * progress)
    return frames


def summarize(frames, reference=False):
    crossing = next((i for i, f in enumerate(frames) if abs(f.offset) >= MARGIN), None)
    end = crossing if crossing is not None else len(frames) - 1
    valid = frames[:end+1]
    tracking = [f for f in frames[:end] if f.enabled and not f.driver]
    return dict(first_reference_s=frames[end].time if crossing is not None else None,
                peak_m=max(abs(f.offset) for f in valid) if crossing is None else None,
                post_event_peak_m=max(abs(f.offset) for f in valid if f.time >= EVENT) if crossing is None else None,
                rms_accel_error=sqrt(sum((f.requested-f.measured)**2 for f in tracking) / len(tracking)) if tracking else None,
                near_limit_s=None if reference else DT * sum(abs(f.effort) >= .999 for f in tracking),
                curvature_bound_s=DT * sum(f.limited for f in tracking),
                end_index=end)
