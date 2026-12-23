import io
import tarfile
import unittest

import zstandard
from openpilot.cereal import log
from aol_audit import analyze, audit


def event(topic, ms=0, **kwargs):
  msg = log.Event.new_message(logMonoTime=ms * 1_000_000, valid=True)
  msg.init(topic).from_dict(kwargs)
  return msg


def fixture(scc=False, brake=False, allowed=False):
  items = [event("carParams", carFingerprint="HYUNDAI_PALISADE", openpilotLongitudinalControl=False)]
  for ms in range(0, 601, 10):
    items.append(event("carState", ms, canValid=True, vEgo=18.0, brakePressed=brake, cruiseState=dict(available=True, enabled=scc)))
  items.append(event("carControl", 600, latActive=scc))
  items.append(log.Event.new_message(logMonoTime=600_000_000, valid=True, pandaStates=[dict(safetyModel="hyundai", controlsAllowed=allowed)]))
  return items


class Audit(unittest.TestCase):
  def test_observation_without_permission(self):
    counts = analyze(fixture())
    self.assertEqual(counts["MAIN only no brake / observations"], 1)
    self.assertEqual(counts["MAIN only no brake / permission"], 0)

  def test_distinguish_permission_and_lateral(self):
    items = fixture(scc=True, allowed=True)
    items[-2].carControl.latActive = False
    counts = analyze(items)
    self.assertEqual(counts["SCC no brake / permission"], 1)
    self.assertEqual(counts["SCC no brake / lateral"], 0)

  def test_report_unexpected_permission_even_when_braking(self):
    self.assertEqual(analyze(fixture(brake=True, allowed=True))["MAIN only braking / permission"], 1)

  def test_reject_incomplete_history(self):
    for issue in ("signal", "drop", "change", "slow"):
      items = fixture()
      if issue == "signal":
        items[40].valid = False
      if issue == "drop":
        del items[40:44]
      if issue == "change":
        items[40].carState.brakePressed = True
      if issue == "slow":
        items[40].carState.vEgo = 0.0
      self.assertEqual(analyze(items)["unstable_or_slow"], 1)

  def test_unknown_board_or_safety_fault(self):
    for issue in ("model", "fault", "invalid", "duplicate"):
      items = fixture()
      if issue == "model":
        items[-1].pandaStates[0].safetyModel = "silent"
      if issue == "fault":
        items[-1].pandaStates[0].safetyRxChecksInvalid = True
      if issue == "invalid":
        items[-1].valid = False
      if issue == "duplicate":
        items[-1].pandaStates = [dict(safetyModel="hyundai")] * 2
      self.assertEqual(analyze(items)["invalid_or_ambiguous_safety"], 1)

  def test_no_future_or_stale_command(self):
    for ms in (574, 601):
      items = fixture()
      items[-2].logMonoTime = ms * 1_000_000
      self.assertEqual(analyze(items)["missing_or_stale_pair"], 1)

  def test_other_configuration(self):
    items = fixture()
    items[0].carParams.openpilotLongitudinalControl = True
    self.assertEqual(analyze(items)["excluded_configuration"], 1)

  def test_future_diagnostic_does_not_reclassify_observation(self):
    for delay, reason in ((10, "SCC changes within 100 ms"), (100, "SCC changes within 100 ms"), (110, "no observed SCC change")):
      with self.subTest(delay=delay):
        items = fixture(allowed=True)
        for offset in range(10, 121, 10):
          items.append(event("carState", 600 + offset, canValid=True, vEgo=18.0, cruiseState=dict(available=True, enabled=offset >= delay)))
        counts = analyze(items)
        self.assertEqual(counts["MAIN only no brake / observations"], 1)
        self.assertEqual(counts["MAIN only no brake / permission"], 1)
        self.assertEqual(counts["MAIN only no brake / disagreement / " + reason], 1)

  def test_diagnostic_rejects_gaps_and_short_windows(self):
    items = fixture(allowed=True)
    self.assertEqual(analyze(items)["MAIN only no brake / disagreement / incomplete window"], 1)
    items.append(event("carState", 650, canValid=True, vEgo=18.0, cruiseState=dict(available=True, enabled=True)))
    self.assertEqual(analyze(items)["MAIN only no brake / disagreement / gap or invalid"], 1)

  def test_archive_aggregate_only(self):
    raw = zstandard.ZstdCompressor().compress(b''.join(msg.to_bytes() for msg in fixture(scc=True, allowed=True)))
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as arc:
      member = tarfile.TarInfo("private-example/rlog.zst")
      member.size = len(raw)
      arc.addfile(member, io.BytesIO(raw))
    buf.seek(0)
    self.assertEqual(
      dict(audit(buf)),
      {"segments": 1, "eligible_segments": 1, "reports": 1, "SCC no brake / observations": 1, "SCC no brake / permission": 1, "SCC no brake / lateral": 1},
    )


if __name__ == "__main__":
  unittest.main()
