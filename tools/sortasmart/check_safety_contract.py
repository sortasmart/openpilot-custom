"""Validate stock Hyundai permission boundaries in the upstream in-memory safety harness."""
import unittest
from opendbc.safety.tests import test_hyundai as hyundai
from opendbc.safety.tests.hyundai_common import Buttons


class StockPermission(unittest.TestCase):
  def fixture(self, longitudinal=False):
    case = (hyundai.TestHyundaiLongitudinalSafety if longitudinal else hyundai.TestHyundaiSafety)()
    case.setUp()
    self.addCleanup(case.tearDown)
    self.assertFalse(case.safety.get_controls_allowed())
    return case

  def test_main_alone_never_grants_factory_permission(self):
    c = self.fixture()
    for pressed in (0, 1, 0):
      self.assertTrue(c._rx(c._button_msg(Buttons.NONE, main_button=pressed)))
      self.assertTrue(c._rx(c._pcm_status_msg(False)))
      self.assertFalse(c.safety.get_controls_allowed())

  def test_factory_scc_exit_removes_permission(self):
    c = self.fixture()
    self.assertTrue(c._rx(c._button_msg(Buttons.SET)))
    self.assertTrue(c._rx(c._pcm_status_msg(True)))
    self.assertTrue(c.safety.get_controls_allowed())
    self.assertTrue(c._rx(c._pcm_status_msg(False)))
    self.assertFalse(c.safety.get_controls_allowed())

  def test_factory_brake_release_does_not_restore_permission(self):
    c = self.fixture()
    self.assertTrue(c._rx(c._button_msg(Buttons.SET)))
    self.assertTrue(c._rx(c._pcm_status_msg(True)))
    self.assertTrue(c.safety.get_controls_allowed())
    self.assertTrue(c._rx(c._user_brake_msg(True)))
    self.assertFalse(c.safety.get_controls_allowed())
    self.assertTrue(c._rx(c._user_brake_msg(False)))
    self.assertFalse(c.safety.get_controls_allowed())

  def test_openpilot_speed_cancel_and_release(self):
    c = self.fixture(True)
    self.assertTrue(c._rx(c._button_msg(Buttons.SET)))
    self.assertTrue(c._rx(c._button_msg(Buttons.NONE)))
    self.assertTrue(c.safety.get_controls_allowed())
    self.assertTrue(c._rx(c._button_msg(Buttons.CANCEL)))
    self.assertFalse(c.safety.get_controls_allowed())
    self.assertTrue(c._rx(c._button_msg(Buttons.NONE)))
    self.assertFalse(c.safety.get_controls_allowed())


if __name__ == '__main__':
  unittest.main()
