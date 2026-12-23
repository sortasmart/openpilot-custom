"""Check the generated display table against every input and all three prior states."""
import json
import unittest
from build_simulator import build
from intent_preview import Preview, Sample, observe


class DisplayTests(unittest.TestCase):
    def test_browser_rows(self):
        rows = json.loads(build().split('const rows=')[1].split(', labels=')[0])
        self.assertEqual(len(rows), 6144)
        for mask in range(2048):
            sample = Sample(main=bool(mask & 1), stock_acc_reported_engaged=bool(mask & 2),
                            brake=bool(mask & 4), accelerator=bool(mask & 8), cancel=bool(mask & 16),
                            steering_input=bool(mask & 32), fault=bool(mask & 64),
                            driver_ready=not (mask & 128), valid=not (mask & 256),
                            steering_disengage=bool(mask & 512), disengage_on_accelerator=bool(mask & 1024))
            for history in range(3):
                s = observe(Preview(requires_rearm=history > 0, cancelled=history == 2), sample)
                self.assertEqual(rows[mask + 2048 * history],
                                 [s.selected, s.requires_rearm, s.lateral.name, s.speed.name, s.cancelled])

    def test_guide_lag_matches_recorded_sequence(self):
        data = build().split("['MAIN off with delayed SCC report',")[1].split('],\n')[0]
        self.assertEqual([r[1] for r in json.loads(data.replace("'", '"'))], [3, 2, 2, 0])

    def test_offline_document(self):
        page = build()
        self.assertIn("default-src 'none'", page)
        for token in ('fetch(', 'WebSocket', 'XMLHttpRequest', 'src=', '/*ROWS*/', '/*LABELS*/'):
            self.assertNotIn(token, page)
