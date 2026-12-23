import unittest

from manual_speed_study import summarize


def window(before, after):
    modes = [before] * 5 + [after] * 6
    states = [[i * 100, True, mode != 'off', mode == 'scc', True, False, False]
              for i, mode in enumerate(modes)]
    controls = [[i * 100, mode == 'scc'] for i, mode in enumerate(modes)]
    return states, controls


class ManualStudyTests(unittest.TestCase):
    def test_main_without_speed(self):
        counts = summarize(*window('off', 'manual'))
        self.assertEqual(counts['main_on', 'windows'], 1)
        self.assertEqual(counts['main_on', 'any_after'], 0)
        self.assertEqual(counts['manual', 'stable'], 0)

    def test_scc_transitions(self):
        for start, end, event in [('manual', 'scc', 'scc_on'), ('scc', 'manual', 'scc_off')]:
            counts = summarize(*window(start, end))
            self.assertEqual(counts[event, 'windows'], 1)
            self.assertEqual(counts[event, 'before'], int(start == 'scc'))
            self.assertEqual(counts[event, 'after'], int(end == 'scc'))

    def test_stable_activity_can_be_detected(self):
        states, controls = window('manual', 'manual')
        controls[5][1] = True
        counts = summarize(states, controls)
        self.assertEqual(counts['manual', 'stable'], 1)
        self.assertEqual(counts['manual', 'stable_active'], 1)
        self.assertEqual(counts['active_before_scc'], 0)

    def test_future_report_not_counted_in_prior_only_check(self):
        states, controls = window('manual', 'scc')
        controls[4] = [430, True]
        counts = summarize(states, controls)
        self.assertEqual(counts['active_before_scc'], 1)
        self.assertEqual(counts['prior_active'], 0)
        self.assertEqual(counts['manual', 'stable_active'], 0)

    def test_moving_and_data_quality_filters(self):
        for field, value in ((0, 43), (1, False), (4, False)):
            states, controls = window('off', 'manual')
            states[0][field] = value
            self.assertEqual(summarize(states, controls)['main_on', 'windows'], 0)
        self.assertEqual(summarize(states[:5], controls[:5])['main_on', 'windows'], 0)

    def test_brake_overlap_is_counted_separately(self):
        states, controls = window('scc', 'manual')
        self.assertEqual(summarize(states, controls)['scc_off', 'no_brake'], 1)
        states[6][5] = True
        counts = summarize(states, controls)
        self.assertEqual(counts['scc_off', 'brake'], 1)
        self.assertEqual(counts['scc_off', 'no_brake'], 0)
