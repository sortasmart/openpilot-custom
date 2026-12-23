"""Read-only Palisade audit. Accept archived full logs and output aggregate counts only."""

from bisect import bisect_right
from collections import Counter
import json
import sys
import tarfile

import zstandard
from openpilot.cereal import log


def analyze(events):
  configs, states, commands, reports = set(), [], [], []
  for e in events:
    name = e.which()
    t = int(e.logMonoTime)
    if name == 'carParams' and e.valid:
      configs.add((e.carParams.carFingerprint, e.carParams.openpilotLongitudinalControl))
    elif name == 'carState':
      s = e.carState
      states.append((t, e.valid and s.canValid and not s.canTimeout, s.vEgo > 2, s.cruiseState.available, s.cruiseState.enabled, s.brakePressed))
    elif name == 'carControl':
      commands.append((t, e.valid, e.carControl.latActive))
    elif name == 'pandaStates':
      boards = [p for p in e.pandaStates if str(p.safetyModel) in ('hyundai', 'hyundaiLegacy')]
      ok = e.valid and len(boards) == 1 and not boards[0].safetyRxChecksInvalid
      reports.append((t, ok, bool(ok and boards[0].controlsAllowed)))
  if configs != {('HYUNDAI_PALISADE', False)}:
    return Counter(excluded_configuration=1)
  result = Counter(eligible_segments=1, reports=len(reports))
  states.sort(key=lambda r: r[0])
  commands.sort(key=lambda r: r[0])
  st = [row[0] for row in states]
  ct = [row[0] for row in commands]
  for t, valid, allowed in reports:
    if not valid:
      result['invalid_or_ambiguous_safety'] += 1
      continue
    i, j = bisect_right(st, t) - 1, bisect_right(ct, t) - 1
    if i < 0 or j < 0 or t - st[i] > 25_000_000 or t - ct[j] > 25_000_000 or not states[i][1] or not commands[j][1]:
      result['missing_or_stale_pair'] += 1
      continue
    # Require stable observations for the preceding half-second, including the left boundary.
    start = bisect_right(st, t - 500_000_000) - 1
    if start < 0 or t - 500_000_000 - st[start] > 25_000_000:
      result['short_history'] += 1
      continue
    span = states[start : i + 1]
    if not all(row[1] and row[2] and row[3:] == states[i][3:] for row in span) or any(not 0 < b[0] - a[0] <= 25_000_000 for a, b in zip(span, span[1:])):
      result['unstable_or_slow'] += 1
      continue
    main, scc, brake = states[i][3:]
    group = 'SCC' if main and scc else 'MAIN only' if main else 'conflict' if scc else 'MAIN off'
    group += ' braking' if brake else ' no brake'
    result[group + ' / observations'] += 1
    if allowed:
      result[group + ' / permission'] += 1
    if commands[j][2]:
      result[group + ' / lateral'] += 1
    if allowed != commands[j][2]:
      # Diagnostic only. Never use later data to change a scored observation.
      k = bisect_right(st, t + 100_000_000)
      future = states[i:k]
      if not all(x[1] for x in future) or any(not 0 < b[0] - a[0] <= 25_000_000 for a, b in zip(future, future[1:])):
        reason = 'gap or invalid'
      elif any(x[4] != scc for x in future):
        reason = 'SCC changes within 100 ms'
      elif st[k - 1] < t + 75_000_000:
        reason = 'incomplete window'
      else:
        reason = 'no observed SCC change'
      result[group + ' / disagreement / ' + reason] += 1
  return result


def audit(stream):
  counts = Counter()
  with tarfile.open(fileobj=stream, mode='r|', bufsize=262144) as archive:
    for member in archive:
      if not member.isfile() or member.name.split('/')[-1] != 'rlog.zst':
        continue
      with zstandard.ZstdDecompressor().stream_reader(archive.extractfile(member)) as src:
        raw = src.read()
      counts.update(analyze(log.Event.read_multiple_bytes(raw)))
      counts['segments'] += 1
      del raw
  if not counts['segments']:
    raise ValueError('No rlog.zst entries found')
  return counts


if __name__ == '__main__':
  print(json.dumps(audit(sys.stdin.buffer), sort_keys=True, indent=2))
