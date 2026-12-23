"""Input is a tar stream from a known source. Never unpack archive paths."""

import sys
import tarfile
import zstandard
import numpy as np
from openpilot.cereal import log
from pathlib import Path

out = Path(sys.argv[1])
out.mkdir(parents=True, mode=0o700, exist_ok=False)
names = {'controlsState', 'carState', 'carControl', 'carOutput', 'vehicleParameters', 'lateralDelay', 'lateralTorqueParameters', 'selfdriveState'}
with tarfile.open(fileobj=sys.stdin.buffer, mode='r|', bufsize=262144) as arc:
  for entry in arc:
    if not entry.isfile() or Path(entry.name).name != "rlog.zst":
      continue
    a, _, b = entry.name.split('/')[0].split('--')
    key = f'{int(a, 16):03d}_{int(b):04d}'
    with zstandard.ZstdDecompressor().stream_reader(arc.extractfile(entry)) as r:
      raw = r.read()
    series = {n: [] for n in names}
    configs = set()
    for m in log.Event.read_multiple_bytes(raw):
      k = m.which()
      if k == 'carParams' and m.valid:
        p = m.carParams
        configs.add((p.carFingerprint, p.openpilotLongitudinalControl, p.lateralTuning.which()))
      if k not in names:
        continue
      v = getattr(m, k)
      if k == 'controlsState':
        if v.lateralControlState.which() != 'torqueState':
          continue
        q = v.lateralControlState.torqueState
        fields = (v.desiredCurvature, q.active, q.output, q.actualLateralAccel, q.desiredLateralAccel, q.i, q.f, q.p)
      elif k == 'carState':
        fields = (v.canValid, v.vEgo, v.steeringAngleDeg, v.steeringPressed, v.cruiseState.available, v.cruiseState.enabled, v.gasPressed, v.brakePressed)
      elif k == 'carControl':
        fields = (v.latActive, v.actuators.torque, v.actuators.curvature)
      elif k == 'vehicleParameters':
        fields = (v.angleOffsetDeg, v.roll, v.stiffnessFactor, v.steerRatio)
      elif k == 'carOutput':
        fields = (v.actuatorsOutput.torque,)
      elif k == 'selfdriveState':
        fields = (v.active,)
      elif k == 'lateralDelay':
        fields = (v.lateralDelay,)
      else:
        fields = (v.useParams, v.latAccelFactorFiltered, v.latAccelOffsetFiltered, v.frictionCoefficientFiltered)
      series[k].append((m.logMonoTime, m.valid, *fields))
    if configs != {('HYUNDAI_PALISADE', False, 'torque')} or any(not data for data in series.values()):
      print('Excluded', key, [k for k, v in series.items() if not v], len(configs), flush=True)
      continue
    t0 = series['carState'][0][0]
    for k, data in series.items():
      x = np.array(data, dtype=float)
      x[:, 0] = (x[:, 0] - t0) / 1e6
      series[k] = x[np.argsort(x[:, 0], kind='stable')]
    with (out / (key + '.npz')).open('xb') as dest:
      np.savez_compressed(dest, **series)
    print(key, len(series['carControl']), int(series['carControl'][:, 2].sum()), flush=True)
