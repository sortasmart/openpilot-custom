"""Count observed transitions in private arrays. No route or time data is exported."""

from collections import Counter
from pathlib import Path
import sys
import unittest
import numpy as np


def transitions(cs, cc):
  # See extract_signals for the column order. Only keep adjacent, valid observations.
  result = {}
  good = (cs[:, 1] == 1) & (cs[:, 2] == 1)
  dt = np.diff(cs[:, 0])
  paired = good[1:] & good[:-1] & (dt > 0) & (dt <= 25)
  main, scc, gas, brake = cs[:, 6:10].astype(bool).T

  def rising(x):
    return np.r_[False, paired & ~x[:-1] & x[1:]]

  result["main_off_scc_still_on_frames"] = int((good & ~main & scc).sum())
  for name, mask in (
    ("MAIN on", rising(main)),
    ("MAIN off", rising(~main)),
    ("SCC on", rising(scc)),
    ("SCC off", rising(~scc)),
    ("Brake on", rising(brake)),
    ("Gas on", rising(gas)),
  ):
    for i in np.flatnonzero(mask):
      if min(cs[i - 1, 3], cs[i, 3]) <= 2:
        continue
      tally = result.setdefault(name, Counter())
      tally["edges"] += 1
      if name == "SCC off" and brake[i]:
        tally["brake held"] += 1
      t = cs[i, 0]
      j, k = np.searchsorted(cc[:, 0], [t, t + 100])
      if j == 0 or k >= len(cc):
        continue
      span = cc[j - 1 : k + 1]
      gaps = np.diff(span[:, 0])
      if not (t - span[0, 0] <= 25 and span[-1, 0] - t <= 125 and np.all(span[:, 1] == 1) and np.all((gaps > 0) & (gaps <= 25))):
        continue
      tally["paired"] += 1
      before, after = bool(span[0, 2]), bool(span[-1, 2])
      tally[("on" if before else "off") + " to " + ("on" if after else "off")] += 1
      if before and np.all(span[:, 2] == 1):
        tally["on throughout"] += 1
  return result


def aggregate(files):
  total = {}
  for path in files:
    with np.load(path, allow_pickle=False) as data:
      for key, value in transitions(data["carState"], data["carControl"]).items():
        if isinstance(value, Counter):
          total.setdefault(key, Counter()).update(value)
        else:
          total[key] = total.get(key, 0) + value
  return total


class TransitionChecks(unittest.TestCase):
  def setUp(self):
    self.cs = np.zeros((30, 10))
    self.cs[:, 0] = np.arange(30) * 10
    self.cs[:, 1:3] = 1
    self.cs[:, 3] = 10
    self.cs[:, 6] = 1
    self.cs[:10, 7] = 1
    self.cc = self.cs[:, :3].copy()
    self.cc[:, 0] += 3
    self.cc[10:, 2] = 0

  def test_crossing(self):
    self.assertEqual(transitions(self.cs, self.cc)["SCC off"]["on to off"], 1)

  def test_no_bridging(self):
    self.cc[12, 1] = 0
    self.assertEqual(transitions(self.cs, self.cc)["SCC off"]["paired"], 0)
    self.cs[9, 2] = 0
    self.assertNotIn("SCC off", transitions(self.cs, self.cc))

  def test_interrupted(self):
    self.cc[13:, 2] = 1
    r = transitions(self.cs, self.cc)["SCC off"]
    self.assertEqual(r["on to on"], 1)
    self.assertEqual(r["on throughout"], 0)


if __name__ == "__main__":
  if len(sys.argv) == 1:
    unittest.main()
  else:
    paths = sorted(Path(sys.argv[1]).glob("*.npz"))
    if not paths:
      raise SystemExit("No segments found")
    print(len(paths), "segments")
    for label, counts in aggregate(paths).items():
      print(label, counts)
