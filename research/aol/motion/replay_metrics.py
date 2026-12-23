"""Summarize replay without exporting timestamps, routes or individual driving records."""

import csv
from pathlib import Path
import sys
import numpy as np
from replay_component import replay, COLS


def statistics(label, a, b):
  if not len(a):
    return dict(group=label, count=0)
  err = abs(a - b)
  return dict(
    group=label,
    count=len(err),
    mean_abs=float(err.mean()),
    median_abs=float(np.median(err)),
    p95_abs=float(np.percentile(err, 95)),
    p99_abs=float(np.percentile(err, 99)),
    max_abs=float(np.max(err)),
    above_0_01=int((err > 0.01).sum()),
    above_0_05=int((err > 0.05).sum()),
  )


def groups(arr):
  a = dict(zip(COLS, arr.T))
  valid = a['matched'].astype(bool)
  active = valid & (a['active'] == 1)
  wheel = a['wheel'] == 1
  output = active & (a['usable_downstream'] == 1)
  rows = []
  assert np.all(np.isfinite(arr[valid]))
  for label, mask in [
    ('Active', active),
    ('Active with steering input', active & wheel),
    ('Active without steering input', active & ~wheel),
    ('Active with accelerator', active & (a['gas'] == 1)),
    ('Active above 0.10 absolute request', active & (np.abs(a['request']) > 0.1)),
    ('Active with brake', active & (a['brake'] == 1)),
    ('Active with SCC', active & (a['scc'] == 1)),
    ('Active with SCC off', active & (a['scc'] == 0)),
    ('Inactive', valid & ~active),
    ('Moving MAIN on SCC off', valid & (a['manual'] == 1)),
  ]:
    rows.append(statistics(label, a['replay'][mask], a['request'][mask]))
  for label, mask in [
    ('Interface vs request', output),
    ('Interface with steering input', output & wheel),
    ('Interface without steering input', output & ~wheel),
  ]:
    rows.append(statistics(label, a['reported_next'][mask], a['request'][mask]))
  return rows


def run_all(paths, target, offset_ms=0):
  if not paths or not 0 <= offset_ms <= 10:
    raise ValueError("Expected segments and a lookback of 0 to 10 ms")
  x = np.concatenate([arr for _, arr in replay(paths, offset_ms)])
  rows = groups(x)
  print(
    'segments',
    len(paths),
    'frames',
    len(x),
    'scored',
    int(x[:, 14].sum()),
    'active total',
    int(x[:, 0].sum()),
    'active with MAIN only',
    int(np.sum((x[:, 0] * x[:, 14] * x[:, 17]))),
  )
  for row in rows:
    print(row['group'], *(round(v, 7) for v in list(row.values())[1:]))
  with target.open('w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=list(statistics("schema", np.zeros(1), np.zeros(1))))
    writer.writeheader()
    writer.writerows(rows)


if __name__ == '__main__':
  run_all(sorted(Path(sys.argv[1]).glob('*.npz')), Path(sys.argv[2]), float(sys.argv[3]) if len(sys.argv) > 3 else 0)
