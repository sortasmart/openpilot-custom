"""Requires the v1.0 checkout, opendbc and Python 3.12. No device access."""
from itertools import product
import math
import unittest
from controller_lab import run, summarize, SCENES, SPEEDS, TAUS
from model import simulate


class ControllerBenchTests(unittest.TestCase):
    def test_finite_and_bounded(self):
        for scene, speed, tau in product(SCENES, SPEEDS, TAUS):
            trace = run(scene, speed, tau)
            self.assertEqual(len(trace), 1201)
            self.assertTrue(all(math.isfinite(f.offset) and abs(f.effort) <= 1.000001 for f in trace))
            self.assertTrue(all(abs(f.requested) <= 3.00001 for f in trace))

    def test_inactive_output(self):
        for scene in ('brake', 'fault', 'drop'):
            trace = run(scene, 54)
            self.assertTrue(trace[399].enabled)
            self.assertTrue(all(not f.enabled and f.effort == 0 for f in trace[400:]))
            self.assertFalse(trace[499].driver)
            self.assertTrue(trace[500].driver)

    def test_driver_input_freezes_integral(self):
        trace = run('steer', 54)
        self.assertTrue(all(f.driver and f.enabled and f.integral == trace[399].integral for f in trace[400:700]))
        self.assertFalse(trace[700].driver)

    def test_initial_rate_limit_changes_original_reference(self):
        original = simulate('drop', 36, independent=True)
        baseline = run('bend', 36, reference=True)
        self.assertAlmostEqual(baseline[0].requested, -0.05)
        self.assertEqual(original[0].offset, baseline[0].offset)
        self.assertGreater(max(abs(p.offset-q.offset) for p, q in zip(original, baseline)), 0.01)

    def test_first_crossing_censors_peaks(self):
        for ref in (True, False):
            trace = run('bend', 72, reference=ref)
            result = summarize(trace, ref)
            self.assertLess(result['first_reference_s'], 4)
            self.assertIsNone(result['post_event_peak_m'])
            self.assertTrue(all(abs(p.offset) < .8 for p in trace[:result['end_index']]))

    def test_uninterrupted_bend(self):
        for speed in (36, 54):
            trace = run('bend', speed)
            self.assertTrue(any(f.effort != 0 for f in trace))
            self.assertIsNone(summarize(trace)['first_reference_s'])

    def test_fault_and_cruise_exit_share_synthetic_gate(self):
        self.assertEqual(run('fault',54), run('drop',54))


if __name__ == '__main__':
    unittest.main()
