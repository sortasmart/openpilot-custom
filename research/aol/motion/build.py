"""Render offline runs to a portable HTML report."""
import csv
import json
from itertools import product
from pathlib import Path
import sys
from model import DELAYS, SCENES, SPEEDS, metrics, simulate


def compute():
    runs = {}
    for scene, speed, delay, hold, independent in product(SCENES, SPEEDS, DELAYS, (0, 1), (0, 1)):
        points = simulate(scene, speed, delay, independent, hold=hold)
        peak, crossing = metrics(points)
        runs[f'{scene}-{speed}-{delay:g}-{hold}-{independent}'] = {
            'peak': round(peak, 4), 'cross': crossing,
            'data': [[round(p.offset, 4), round(p.speed / .44704, 1), int(p.assist), int(p.driver),
                      round(p.target, 3)] for p in points[::5]]}
    return runs


def build(runs):
    html = Path(__file__).with_name('report.html.in').read_text()
    return html.replace('/*SCENES*/', json.dumps(SCENES)).replace('/*RUNS*/', json.dumps(runs, separators=(',', ':')))


if __name__ == '__main__':
    runs = compute()
    page = build(runs)
    Path(sys.argv[1]).write_text(page)
    if len(sys.argv) > 2:
        with Path(sys.argv[2]).open('w', newline='') as stream:
            out = csv.writer(stream)
            out.writerow(['scenario', 'initial_mph', 'selected_delay_s', 'selected_wheel_assumption', 'handover_applies', 'strategy',
                          'peak_abs_offset_after_event_m', 'first_reference_crossing_s_from_start'])
            for key, run in runs.items():
                name, speed, delay, hold, independent = key.split('-')
                gap = name not in ('manual', 'gas', 'steer') and not (name == 'drop' and independent == '1')
                out.writerow([SCENES[name][0], speed, delay,
                              'hold' if hold == '1' else 'relax', 'yes' if gap else 'no',
                              'independent request' if independent == '1' else 'cruise required',
                              run['peak'], run['cross']])
