import unittest
from pedal_study import summarize, pair


def example(brake=True):
    states = [[i*100, True, True, i < 5 or not brake, True, brake and i >= 5, not brake and i >= 5] for i in range(11)]
    controls = [[i*100+10, i < 5 or not brake] for i in range(11)]
    return states, controls


class PedalStudyTests(unittest.TestCase):
    def test_sustained_press_counted_once(self):
        totals = summarize(*example())
        self.assertEqual(totals['event', 'brake', True, False], 1)
        self.assertEqual(totals['sample', 'brake', False, False], 6)

    def test_continuous_accelerator_flag(self):
        totals = summarize(*example(False))
        self.assertEqual(totals['all_active', 'gas'], 1)
        self.assertEqual(totals['after', 'gas', 2, True], 1)

    def test_missing_invalid_ambiguous_and_reused_reports(self):
        states, controls = example()
        for series in ([], [[-50, True], [50, False]], [[0, None]], [[51, True]]):
            self.assertIsNone(next(pair(states, series))[-1])
        states[1][0] = 40
        self.assertIsNone(list(pair(states, controls))[1][-1])

    def test_exclude_confounded_windows(self):
        for row, column, value in [(4, 5, True), (6, 6, True), (8, 2, False),
                                    (0, 1, False), (1, 4, False), (2, 0, 257)]:
            states, controls = example()
            states[row][column] = value
            self.assertFalse(any(k[0] == 'event' for k in summarize(states, controls)))

    def test_segment_boundary(self):
        states, controls = example()
        for sl in (slice(None, 5), slice(5, None)):
            self.assertFalse(any(k[0] == 'event' for k in summarize(states[sl], controls[sl])))

    def test_transient_drop_is_not_continuity(self):
        states, controls = example(False)
        controls[6][1] = False
        totals = summarize(states, controls)
        self.assertEqual(totals['event', 'gas', True, True], 1)
        self.assertEqual(totals['all_active', 'gas'], 0)
