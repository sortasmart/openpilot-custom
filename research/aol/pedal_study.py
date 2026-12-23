"""Count anonymous recorded flags in separate 10 Hz segments. No control interfaces."""
from bisect import bisect_left
from collections import Counter
import json
import sys


def pair(states, controls, tolerance_ms=50):
    """Match each observation to a unique nearest control report within the specified tolerance."""
    times = [row[0] for row in controls]
    last = -1
    for t, valid, main, scc, moving, brake, gas in states:
        i = bisect_left(times, t)
        choices = sorted((abs(times[k] - t), k) for k in (i - 1, i) if 0 <= k < len(times))
        active = None
        if choices and choices[0][0] <= tolerance_ms and (len(choices) == 1 or choices[0][0] < choices[1][0]):
            k = choices[0][1]
            if k > last and valid:
                active = controls[k][1]
                last = k
        pedal = 'both' if brake and gas else 'brake' if brake else 'gas' if gas else 'neither'
        yield t, valid and main and moving, scc, pedal, active


def summarize(states, controls, tolerance_ms=50):
    rows = list(pair(states, controls, tolerance_ms))
    totals = Counter(segments=1)
    for i, (t, eligible, scc, pedal, active) in enumerate(rows):
        if not eligible:
            continue
        totals['eligible'] += 1
        if active is None:
            totals['unmatched'] += 1
            continue
        totals['sample', pedal, scc, active] += 1
        if pedal not in ('brake', 'gas') or i < 5 or i + 5 >= len(rows):
            continue
        window = rows[i-5:i+6]
        if not all(row[1] and row[4] is not None and abs(row[0] - t - 100 * (k - 5)) <= 35
                   for k, row in enumerate(window)):
            continue
        if any(row[3] != 'neither' for row in window[:5]):
            continue
        if any(row[3] not in (pedal, 'neither') for row in window[5:]):
            continue
        before, after = window[0], window[-1]
        totals['event', pedal, before[4], after[4]] += 1
        totals['cruise', pedal, before[2], after[2]] += 1
        if not before[4] and not before[2] and not after[2] and not after[4]:
            totals['manual_both_ends', pedal] += 1
        if before[4]:
            totals['started_active', pedal, before[2], after[2], after[4]] += 1
            for offset in (1, 2, 3, 4, 5):
                totals['after', pedal, offset, window[5 + offset][4]] += 1
            if all(row[4] for row in window):
                totals['all_active', pedal] += 1
    return totals


if __name__ == '__main__':
    counts = Counter()
    for line in sys.stdin:
        counts.update(summarize(*json.loads(line), tolerance_ms=int(sys.argv[1]) if len(sys.argv) > 1 else 50))
    for key, value in sorted(counts.items(), key=lambda item: str(item[0])):
        print(key, value)
