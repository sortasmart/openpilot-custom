from pathlib import Path
import tempfile
import unittest
import numpy as np
from replay_component import align, downstream, replay
from replay_metrics import groups


def fixture(active):
  t = np.arange(0.0, 2000.0, 10.0)

  def values(*args):
    return np.column_stack((t, np.ones(len(t)), *(np.full(len(t), x) for x in args)))

  frames = dict(
    carState=values(1, 20, 0, 0, 1, active, 0, 0),
    carControl=values(active, 0.34, 0.001),
    carOutput=values(0),
    vehicleParameters=values(0, 0, 1, 16),
    lateralDelay=values(0.20),
    lateralTorqueParameters=values(0, 2.5, 0, 0.1),
    selfdriveState=values(active),
    controlsState=values(0.001, active, 0.34, 0, 0, 0, 0, 0),
  )
  frames['carControl'][:, 0] += 0.12
  return frames


class TestReplay(unittest.TestCase):
  def test_no_future_or_stale_input(self):
    x = np.array([[0.0, 1, 2], [10.0, 1, 3], [20.0, 0, 4]])
    a, ok = align(x, np.array([-1.0, 7.0, 9.0, 10.0, 20.0]), 8)
    self.assertEqual(ok.tolist(), [False, True, False, True, False])
    self.assertEqual(a[1, 2], 2)

  def test_publication_order(self):
    co = np.array([[0, 1, 0], [10, 1, 11], [20, 1, 22], [30, 1, 33]])
    values, ok = downstream(np.array([3.0, 13.0, 29.0]), co)
    self.assertEqual(ok.tolist(), [True, True, False])
    self.assertEqual(values[:2].tolist(), [22, 33])

  def run_one(self, frames):
    with tempfile.TemporaryDirectory() as temp:
      file = Path(temp) / '000_0000.npz'
      np.savez(file, **frames)
      return next(replay([file]))[1]

  def test_targets_do_not_feed_controller(self):
    data = fixture(True)
    first = self.run_one(data)
    data['carControl'][:, 3] = -0.83
    data['controlsState'][:, 4:] = 0.12
    second = self.run_one(data)
    np.testing.assert_array_equal(first[:, 1], second[:, 1])
    self.assertTrue(np.any(first[:, 1]))
    self.assertNotEqual(groups(first)[0]['mean_abs'], groups(second)[0]['mean_abs'])

  def test_qc_excludes_missing_or_inconsistent_records(self):
    data = fixture(True)
    data['carControl'][122, 0] += 6
    data['carControl'][125, 2] = 0
    data['carState'][128, 2] = 0
    result = self.run_one(data)
    self.assertFalse(result[[122, 125, 128], 14].any())
    self.assertTrue(result[132, 14])
    self.assertFalse(result[:100, 14].any())

  def test_disabled_returns_zero(self):
    result = self.run_one(fixture(False))
    self.assertTrue(np.all(result[:, 1] == 0))


if __name__ == '__main__':
  unittest.main()
