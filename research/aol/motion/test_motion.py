from itertools import product
from math import isfinite
import unittest

from .model import DELAYS, DURATION, EVENT, MARGIN, SCENES, SPEEDS, STOP, metrics, simulate


class MotionTests(unittest.TestCase):
    def test_only_nondisabling_cruise_changes_differ(self):
        for scene in SCENES:
            if scene not in ('manual', 'drop'):
                self.assertEqual(simulate(scene, independent=False), simulate(scene))

    def test_no_assist_after_stop_or_recovery(self):
        for scene, independent, hold in product(STOP, (False, True), (False, True)):
            points = simulate(scene, independent=independent, hold=hold)
            self.assertTrue(points[399].assist)
            self.assertFalse(any(p.assist for p in points[400:]))
            self.assertFalse(points[499].driver)
            self.assertTrue(points[500].driver)

    def test_speed_is_identical_between_models(self):
        for scene in SCENES:
            self.assertEqual([p.speed for p in simulate(scene)], [p.speed for p in simulate(scene, independent=False)])

    def test_manual_speed_has_driver_from_start(self):
        self.assertTrue(all(p.driver and not p.assist for p in simulate('manual', independent=False)))
        self.assertTrue(all(p.assist and not p.driver for p in simulate('manual')))

    def test_cruise_exit(self):
        gated = simulate('drop', independent=False)
        other = simulate('drop')
        self.assertEqual(gated[:400], other[:400])
        self.assertFalse(gated[400].assist)
        self.assertTrue(other[400].assist)
        self.assertFalse(gated[400].driver)

    def test_driver_priority(self):
        points = simulate('steer')
        self.assertTrue(all(p.assist and p.driver for p in points[400:700]))
        self.assertFalse(points[700].driver)
        self.assertGreater(max(p.offset for p in points[400:800]), 0.3)
        self.assertLess(abs(points[-1].offset), 0.05)

    def test_handover_sensitivity(self):
        peaks = [metrics(simulate('fault', delay=d))[0] for d in DELAYS]
        self.assertTrue(peaks[0] < MARGIN < peaks[1] < peaks[2])
        self.assertLess(metrics(simulate('fault', hold=True))[0], peaks[1])

    def test_all_runs_and_numerical_convergence(self):
        for scene, speed, delay, independent, hold in product(SCENES, SPEEDS, DELAYS, (False,True), (False,True)):
            points = simulate(scene, speed, delay, independent, hold=hold)
            self.assertEqual(len(points), DURATION * 100 + 1)
            self.assertTrue(all(isfinite(p.offset) and isfinite(p.wheel) for p in points))
            peak, crossing = metrics(points)
            fine = metrics(simulate(scene, speed, delay, independent, hz=200, hold=hold))[0]
            self.assertLess(abs(peak-fine), 0.025, (scene, speed, delay, hold))
            self.assertEqual(crossing is not None, peak >= MARGIN)
            if crossing is not None:
                self.assertGreaterEqual(crossing, EVENT)
