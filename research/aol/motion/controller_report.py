"""Generate anonymous synthetic results only. Run in the pinned research checkout."""
from pathlib import Path
from itertools import product
import csv
import json
import sys
from controller_lab import run, summarize, SCENES, SPEEDS, TAUS
from model import simulate

NAMES = ['Continuous bend', 'Driver steering', 'Accelerator', 'Brake', 'Cruise exit', 'Lane signal loss']


def report(folder):
    data, rows = {}, []
    for name, speed, tau in product(SCENES, SPEEDS, TAUS):
        group = []
        for ref in (False, True):
            frames = run(name, speed, tau, reference=ref)
            values = summarize(frames, ref)
            end = values.pop('end_index')
            rows.append(dict(scene=name, initial_mph=speed, response_s=tau,
                             model='limited reference' if ref else 'stock torque', **values))
            group.append([round(f.offset, 5) for f in frames[:end+1]])
        if tau == .16:
            original = simulate('drop' if name == 'bend' else name, speed, independent=name == 'bend')
            end = next((i for i, f in enumerate(original) if abs(f.offset) >= .8), len(original)-1)
            group.append([round(f.offset, 5) for f in original[:end+1]])
        data[f'{name}-{speed}-{tau:g}'] = group
    with (folder/'Controller-runs.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    base = Path(__file__).with_name('report.html.in').read_text()
    css = base.split('<style>')[1].split('</style>')[0]
    page = Path(__file__).with_name('controller.html.in').read_text()
    page = page.replace('/*STYLE*/', css).replace('/*DATA*/', json.dumps(data, separators=(',', ':')))
    page = page.replace('/*NAMES*/', json.dumps(dict(zip(SCENES, NAMES))))
    (folder/'Controller-comparison.html').write_text(page)


if __name__ == '__main__':
    report(Path(sys.argv[1]))
