"""Compare a pinned settings panel with stock engagement and the AOL display study."""

from dataclasses import replace
from itertools import product
import unittest

from check_engagement import Bench
from intent_preview import LateralDisplay, SpeedDisplay, SpeedPreference
import test_speed_setting as ui


class Combined(unittest.TestCase):
  def setUp(self):
    self.screen = ui.SpeedSettingTest()
    self.screen.setUp()
    self.screen.ui.CP = Bench().CP
    self.screen.load()

  def next_session(self):
    # Simulate reading the persisted choice at startup, without running device services.
    op = self.screen.params.get_bool(ui.KEY)
    bench = Bench(op)
    self.screen.ui.CP = bench.CP
    self.screen.load()
    self.assertEqual(self.screen.item.initial_state, op)
    preference = SpeedPreference.OPENPILOT if op else SpeedPreference.STOCK
    bench.preview = replace(bench.preview, preference=preference)
    self.assertEqual(bench.step(main=False), (False, False))
    self.assertEqual(bench.step(button="mainCruise", pressed=True), (False, False))
    self.assertEqual(bench.preview.lateral, LateralDisplay.REQUESTED)
    return bench

  def select(self, op):
    if op:
      self.screen.request()[1](1)
    else:
      self.screen.item.callback(False)
    self.assertTrue(self.screen.values.pop(ui.CYCLE))
    self.assertEqual(self.screen.values[ui.KEY], op)
    return self.next_session()

  def test_switch_and_restore_do_not_engage(self):
    initial = self.next_session()
    self.assertTrue(initial.CP.pcmCruise)
    alternate = self.select(True)
    self.assertTrue(alternate.CP.openpilotLongitudinalControl)
    self.assertTrue(initial.CP.pcmCruise)
    restored = self.select(False)
    self.assertTrue(restored.CP.pcmCruise)
    self.assertFalse(restored.CP.openpilotLongitudinalControl)

  def test_rejected_confirmation_keeps_factory(self):
    for invalid in ("dismissed", "onroad", "engaged", "lost_vehicle"):
      with self.subTest(invalid=invalid):
        self.setUp()
        _, confirm = self.screen.request()
        if invalid == "onroad":
          self.screen.ui.is_offroad.return_value = False
        if invalid == "engaged":
          self.screen.ui.engaged = True
        if invalid == "lost_vehicle":
          self.screen.ui.CP = None
        confirm(int(invalid != "dismissed"))
        self.assertNotIn(ui.CYCLE, self.screen.values)
        self.assertFalse(self.screen.params.get_bool(ui.KEY))
        self.assertTrue(self.next_session().CP.pcmCruise)

  def test_release_build_clears_prior_alpha_preference(self):
    self.select(True)
    self.screen.values["IsReleaseBranch"] = True
    self.screen.load()
    self.screen.item.set_visible.assert_called_with(False)
    self.assertTrue(self.next_session().CP.pcmCruise)

  def test_cancel_does_not_erase_parked_choice(self):
    for op in (True, False):
      b = self.select(op)
      self.assertEqual(b.engage(), (True, op))
      before = dict(self.screen.values)
      self.assertEqual(b.step(button="cancel", pressed=True), (False, False))
      for _ in range(100):
        self.assertEqual(b.step(), (False, False))
        self.assertFalse(b.preview.selected)
        self.assertEqual(b.preview.lateral, LateralDisplay.OFF)
      self.assertEqual(self.screen.values, before)
      self.assertEqual(self.next_session().CP.openpilotLongitudinalControl, op)

  def test_factory_cancel_with_late_status_is_unconfirmed(self):
    for delay in (1, 2, 10, 100):
      b = self.next_session()
      b.engage()
      for i in range(delay):
        flags = b.step(scc=True, button="cancel" if i == 0 else None, pressed=i == 0)
        self.assertEqual(flags, (True, False))
        self.assertEqual(b.preview.speed, SpeedDisplay.SCC_REPORTED)
        self.assertEqual(b.preview.lateral, LateralDisplay.OFF)
      self.assertEqual(b.step(), (False, False))
      self.assertEqual(b.preview.speed, SpeedDisplay.MANUAL)

  def test_set_and_resume_while_main_remains_on(self):
    for op in (True, False):
      self.select(op)
      for button in ("decelCruise", "accelCruise"):
        with self.subTest(op=op, button=button):
          b = self.next_session()
          b.engage()
          b.step(button="cancel", pressed=True)
          self.assertEqual(b.step(), (False, False))
          self.assertEqual(b.step(button=button, pressed=True), (False, False))
          self.assertEqual(b.step(button=button, scc=not op), (True, op))
          self.assertFalse(b.preview.selected)
          self.assertTrue(b.preview.cancelled)
          if not op:
            self.assertEqual(b.preview.speed, SpeedDisplay.SCC_REPORTED)
          b.step(main=False)
          self.assertEqual(b.step(button="mainCruise", pressed=True), (False, False))
          self.assertEqual(b.preview.lateral, LateralDisplay.REQUESTED)
          self.assertEqual(b.preview.speed, SpeedDisplay.MANUAL)

  def test_cancel_when_main_also_turns_off(self):
    for op in (True, False):
      b = self.select(op)
      b.engage()
      self.assertEqual(b.step(main=False, button="cancel", pressed=True), (False, False))
      self.assertFalse(b.preview.selected)
      self.assertEqual(b.step(main=False), (False, False))
      self.assertEqual(b.step(button="mainCruise", pressed=True), (False, False))
      self.assertTrue(b.preview.selected)
      self.assertEqual(b.preview.speed, SpeedDisplay.MANUAL)

  def test_cancel_with_concurrent_inputs(self):
    for op in (True, False):
      self.select(op)
      for wheel, gas, brake, fault, valid in product((False, True), repeat=5):
        with self.subTest(op=op, wheel=wheel, gas=gas, brake=brake, fault=fault, valid=valid):
          b = self.next_session()
          self.assertEqual(b.engage(), (True, op))
          self.assertEqual(
            b.step(button="cancel", pressed=True, steeringPressed=wheel, gasPressed=gas, brakePressed=brake, steerFaultPermanent=fault, canValid=valid),
            (False, False),
          )
          self.assertFalse(b.preview.selected)
          self.assertTrue(b.preview.cancelled)
          self.assertEqual(b.step(), (False, False))
          self.assertEqual(b.preview.lateral, LateralDisplay.OFF)


if __name__ == "__main__":
  unittest.main()
