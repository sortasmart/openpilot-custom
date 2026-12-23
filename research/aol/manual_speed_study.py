"""Compare reported lateral activity with factory cruise in anonymous 10 Hz segments."""
from bisect import bisect_right
from collections import Counter
import json
import sys

from pedal_study import pair


def summarize(states, controls, tolerance_ms=50):
    # Keep MAIN distinct from motion so a MAIN change at rest isn't counted as a moving one.
    rows = list(pair(states, controls, tolerance_ms))
    times = [t for t, _ in controls]
    counts = Counter(segments=1)
    for i, (t, eligible, scc, _, lateral) in enumerate(rows):
        if not eligible:
            continue
        mode = 'scc' if scc else 'manual'
        counts[mode, 'eligible'] += 1
        if lateral is not None:
            counts[mode, 'paired'] += 1
            counts[mode, 'active'] += int(lateral)
        if not scc:
            # Independent sensitivity check using only reports at or before the state.
            k = bisect_right(times, t) - 1
            if k >= 0 and t - times[k] <= tolerance_ms and controls[k][1] is not None:
                counts['prior_matched'] += 1
                counts['prior_active'] += int(controls[k][1])
            if lateral and (k < 0 or times[k] < t - tolerance_ms or controls[k][1] is not True):
                counts['active_without_prior_confirmation'] += 1
            if lateral and i+1 < len(rows):
                nxt = rows[i+1]
                if nxt[1] and nxt[2] and 65 <= nxt[0] - t <= 135:
                    counts['active_before_scc'] += 1
        if i < 5 or i + 5 >= len(rows):
            continue
        span = rows[i-5:i+6]
        if not all(states[i-5+j][1] and states[i-5+j][4] and r[4] is not None
                   and abs(r[0]-t-100*(j-5)) <= 35 for j, r in enumerate(span)):
            continue
        # A centered sample is stable only if MAIN and SCC agree across the whole second.
        if all(r[1] and r[2] == scc for r in span):
            counts[mode, 'stable'] += 1
            counts[mode, 'stable_active'] += int(lateral)
        main_on = all(not r[1] and not r[2] for r in span[:5])
        if main_on and all(r[1] and not r[2] for r in span[5:]):
            change = 'main_on'
        elif all(r[1] and r[2] != scc for r in span[:5]) and all(r[1] and r[2] == scc for r in span[5:]):
            change = 'scc_on' if scc else 'scc_off'
        else:
            continue
        if change == 'scc_off':
            brake = any(r[3] in ('brake', 'both') for r in span)
            counts[change, 'brake' if brake else 'no_brake'] += 1
        counts[change, 'windows'] += 1
        counts[change, 'before'] += int(span[0][4])
        counts[change, 'after'] += int(span[-1][4])
        counts[change, 'any_after'] += int(any(r[4] for r in span[5:]))
    return counts


if __name__ == '__main__':
    total = Counter()
    for line in sys.stdin:
        total.update(summarize(*json.loads(line), tolerance_ms=int(sys.argv[1]) if len(sys.argv) > 1 else 50))
    for key, value in sorted(total.items(), key=lambda item: str(item[0])):
        print(key, value)
