"""Build a standalone, display-only review of the Palisade preview."""
from pathlib import Path
import json
import sys

from intent_preview import Preview, Sample, observe

FIELDS = ('main', 'stock_acc_reported_engaged', 'brake', 'accelerator', 'cancel',
          'steering_override', 'fault', 'driver_ready', 'valid')
LABELS = ('MAIN available', 'Hyundai SCC engaged', 'Brake', 'Accelerator', 'Cancel',
          'Steering override', 'Fault', 'Driver unavailable', 'Signal lost')


def sample(mask):
    bits = {key: bool(mask & (1 << i)) for i, key in enumerate(FIELDS)}
    for key in ('driver_ready', 'valid'):
        bits[key] = not bits[key]
    return Sample(**bits)


def table():
    rows = []
    for i in range(1024):
        state = observe(Preview(requires_rearm=i >= 512), sample(i & 511))
        rows.append([state.selected, state.requires_rearm, state.lateral.name, state.speed.name])
    return rows


def build():
    template = Path(__file__).with_name('simulator.html.in').read_text()
    return template.replace('/*ROWS*/', json.dumps(table(), separators=(',', ':'))).replace(
        '/*LABELS*/', json.dumps(LABELS))


if __name__ == '__main__':
    Path(sys.argv[1]).write_text(build())
