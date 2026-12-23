"""Read numeric Palisade segments. Reconstruct torque requests without vehicle I/O."""

from types import SimpleNamespace
import numpy as np

from opendbc.car.hyundai.interface import CarInterface, CAR
from opendbc.car.vehicle_model import VehicleModel
from openpilot.selfdrive.controls.lib.latcontrol_torque import LatControlTorque

# Timestamps in ms relative to the first carState in a segment.
AGES = {'carState': 25, 'carOutput': 25, 'selfdriveState': 25, 'vehicleParameters': 150, 'lateralDelay': 750, 'lateralTorqueParameters': 750}
COLS = 'active replay request reported speed wheel scc gas brake calc_accel logged_accel integral actual_i sat matched reported_next usable_downstream manual prior_driver'.split()


def align(series, times, age):
  indices = np.searchsorted(series[:, 0], times, side='right') - 1
  values = series[indices.clip(min=0)]
  valid = (indices >= 0) & (times - values[:, 0] <= age) & (values[:, 1] == 1)
  values[indices < 0] = 0.0  # No later data in the warmup period.
  return values, valid


def downstream(times, reports):
  """Second carOutput after publication, based on card state_publish before controls_update."""
  first = np.searchsorted(reports[:, 0], times, side='right')
  second = first + 1
  a = reports[first.clip(max=len(reports) - 1)]
  b = reports[second.clip(max=len(reports) - 1)]
  ok = (
    (second < len(reports))
    & (a[:, 1] == 1)
    & (b[:, 1] == 1)
    & (a[:, 0] - times <= 15)
    & (b[:, 0] - times >= 8)
    & (b[:, 0] - times <= 25)
    & (b[:, 0] - a[:, 0] >= 5)
    & (b[:, 0] - a[:, 0] <= 15)
  )
  return b[:, 2], ok


def replay(files, offset_ms=0.0):
  cp = CarInterface.get_non_essential_params(CAR.HYUNDAI_PALISADE).as_reader()
  vm = VehicleModel(cp)
  last = {}
  prev = None
  frame_count = 0
  for path in files:
    with np.load(path, allow_pickle=False) as archive:
      series = {k: archive[k] for k in archive.files}
    route, segment = map(int, path.stem.split('_'))
    if prev != (route, segment - 1):
      ctrl = LatControlTorque(cp, CarInterface(cp), 0.01)
      last = {}
      limited = False
      frame_count = 0
    prev = route, segment
    cs = series['controlsState']
    times = cs[:, 0]
    good = cs[:, 1].astype(bool)
    inputs = {}
    for k, age in AGES.items():
      source = series[k]
      if k in last:
        source = np.vstack((last[k], source))
      inputs[k], ok = align(source, times - offset_ms, age)
      # Invalid live tuning means the controller retains its last valid values.
      if k != 'lateralTorqueParameters':
        good &= ok
      else:
        use_tune = ok
      last[k] = source[-1].copy()
      last[k][0] -= series['carState'][-1, 0] + 10.0
    # controlsd publishes controlsState immediately before carControl.
    cc = series['carControl']
    ix = np.searchsorted(cc[:, 0], times)
    target = cc[ix.clip(max=len(cc) - 1)]
    later, usable = downstream(target[:, 0], series['carOutput'])
    # Ambiguous duplicate matches must not contribute twice.
    repeated = np.diff(ix) == 0
    good[1:] &= ~repeated
    good[:-1] &= ~repeated
    good &= (ix < len(cc)) & (target[:, 0] - times <= 5) & (target[:, 1] == 1)
    good &= (target[:, 2] == cs[:, 3]) & (np.abs(target[:, 4] - cs[:, 2]) < 1e-6)
    good &= inputs['carState'][:, 2].astype(bool)
    good &= np.arange(len(cs)) + frame_count >= 100
    # Exclude segment joins from reporting, keeping history for the next samples.
    good &= times >= 1000
    good &= times < series['carState'][-1, 0] - 20
    frame_count += len(cs)
    output = np.empty((len(cs), len(COLS)))
    for i, row in enumerate(cs):
      t, _, desired, active, _, measured, _, logged_i, *_ = row
      _, _, _, v, angle, steering, main, scc, gas, brake = inputs['carState'][i]
      _, _, angle_offset, roll, stiffness, ratio = inputs['vehicleParameters'][i]
      _, _, use, factor, bias, friction = inputs['lateralTorqueParameters'][i]
      if use_tune[i] and use and factor > 0:
        ctrl.update_torque_parameters(float(factor), float(bias), float(friction))
      vm.update_params(max(stiffness, 0.1), max(ratio, 0.1))
      state = SimpleNamespace(vEgo=float(v), steeringAngleDeg=float(angle), steeringPressed=bool(steering))
      params = SimpleNamespace(roll=float(roll), angleOffsetDeg=float(angle_offset))
      if not active:
        ctrl.reset()
      result, _, diag = ctrl.update(bool(active), state, vm, params, limited, float(desired), False, float(inputs['lateralDelay'][i, 2]))
      reported = inputs['carOutput'][i, 2]
      if inputs['selfdriveState'][i, 2]:
        limited = abs(result - reported) > 0.01
      output[i] = (
        active,
        result,
        target[i, 3],
        reported,
        v,
        steering,
        scc,
        gas,
        brake,
        diag.actualLateralAccel,
        measured,
        ctrl.pid.i,
        logged_i,
        abs(result) >= 0.999,
        good[i],
        later[i],
        usable[i],
        bool(main and not scc and v > 2),
        inputs['selfdriveState'][i, 2],
      )
    yield path, output
